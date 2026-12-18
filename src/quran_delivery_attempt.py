"""Fail-closed reservation ledger for Telegram Quran video delivery.

A reservation is committed to the active Git branch before calling Telegram.
If the outcome is ambiguous, the pending file remains and later sends are blocked.
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from record_quran_delivery import MAHER, add_reciter_ayah_references, get_reciter_ayah_references


def _read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def delivery_duration_limit_seconds(selected_verses: list[int]) -> float:
    """Return the hard delivery ceiling: 60 seconds for any complete-ayah part."""
    if not isinstance(selected_verses, list) or not selected_verses:
        raise ValueError("Delivery duration requires at least one selected ayah.")
    return 60.0


def guard_no_pending(pending_path: Path, history_path: Path | None = None) -> None:
    if not pending_path.exists():
        return
    pending = _read_json(pending_path, {})
    if isinstance(pending, dict) and pending.get("status") == "not_sent_confirmed":
        if pending.get("outcome_uncertain") is True:
            raise RuntimeError("Telegram outcome has a permanent uncertainty marker; manual reconciliation required.")
        # A recorded failure before the HTTP request was sent is safe to release.
        # Require explicit transport-phase evidence; never infer this from a generic timeout.
        reservation_run_id = pending.get("reservation_run_id")
        evidence_run_id = pending.get("failure_evidence_run_id")
        http_code = pending.get("http_status_code")
        explicit_rejection = (
            http_code in {400, 401, 403, 429}
            and pending.get("http_request_sent") is True
        )
        proven_pre_request_failure = (
            pending.get("transport_phase") in {
                "tls_handshake_before_http_request",
                "handler_initialization_before_http_request",
            }
            and pending.get("http_request_sent") is False
        )
        if (
            isinstance(reservation_run_id, bool)
            or not isinstance(reservation_run_id, int)
            or reservation_run_id <= 0
            or isinstance(evidence_run_id, bool)
            or not isinstance(evidence_run_id, int)
            or evidence_run_id != reservation_run_id
            or not (explicit_rejection or proven_pre_request_failure)
        ):
            raise RuntimeError("Not-sent recovery record lacks matching, verified run evidence; manual reconciliation required.")
        pending_path.unlink()
        print(
            f"Released unsent Telegram reservation {pending.get('candidate_id')} "
            f"after verified pre-request rejection (run {pending.get('failure_evidence_run_id')}); "
            "Quran delivery history was not changed."
        )
        return
    if isinstance(pending, dict) and pending.get("status") == "telegram_confirmed":
        if history_path is None:
            raise RuntimeError("Confirmed Telegram reservation requires delivery history reconciliation.")
        message_id = pending.get("telegram_message_id")
        refs = pending.get("ayah_references")
        if not isinstance(message_id, int) or message_id <= 0 or not isinstance(refs, list) or not refs:
            raise RuntimeError("Confirmed Telegram reservation is malformed; refusing automatic reconciliation.")
        history = _read_json(history_path, {"schema_version": 1, "ayah_references": [], "deliveries": []})
        if history.get("schema_version") != 1 or not isinstance(history.get("ayah_references"), list) or not isinstance(history.get("deliveries"), list):
            raise ValueError("Quran delivery history is malformed or unsupported.")
        selected_reciter = pending.get("selected_reciter", MAHER)
        if set(refs).intersection(get_reciter_ayah_references(history, selected_reciter)):
            raise RuntimeError("Confirmed pending ayahs overlap this reciter's delivery history; manual reconciliation required.")
        add_reciter_ayah_references(history, selected_reciter, refs)
        history["deliveries"].append({
            "candidate_id": pending.get("candidate_id"),
            "surah_number": pending.get("surah_number"),
            "selected_verses": pending.get("selected_verses"),
            "selected_reciter": selected_reciter,
            "ayah_references": refs,
            "telegram_message_id": message_id,
            "delivered_at_utc": pending.get("telegram_confirmed_at_utc"),
            "reconciled_from_pending": True,
        })
        _write_json(history_path, history)
        pending_path.unlink()
        print(f"Reconciled Telegram-confirmed delivery {pending.get('candidate_id')} (message_id={message_id}).")
        return
    candidate_id = pending.get("candidate_id", "unknown") if isinstance(pending, dict) else "unknown"
    raise RuntimeError(
        f"Unresolved Telegram delivery attempt for {candidate_id}; refusing another automatic send."
    )


def mark_not_sent_confirmed(
    pending_path: Path,
    candidate_id: str,
    transport_phase: str,
    run_id: int,
    http_status_code: int | None = None,
) -> None:
    """Mark a reservation releasable only with a Telegram rejection or proven pre-request failure."""
    allowed_phases = {
        "tls_handshake_before_http_request",
        "handler_initialization_before_http_request",
    }
    explicit_rejection = http_status_code in {400, 401, 403, 429}
    proven_pre_request_failure = transport_phase in allowed_phases and http_status_code is None
    if not (explicit_rejection or proven_pre_request_failure) or isinstance(run_id, bool) or not isinstance(run_id, int) or run_id <= 0:
        raise ValueError("An allowed HTTP rejection or proven pre-request phase and a valid GitHub run ID are required.")
    pending = _read_json(pending_path)
    if isinstance(pending, dict) and pending.get("outcome_uncertain") is True:
        raise RuntimeError("Telegram outcome was previously uncertain; refusing not-sent recovery.")
    if (
        not isinstance(pending, dict)
        or pending.get("candidate_id") != candidate_id
        or pending.get("status") != "sending_or_outcome_unknown"
        or pending.get("reservation_run_id") != run_id
    ):
        raise RuntimeError("No matching unresolved Telegram reservation from this run; refusing recovery.")
    pending["status"] = "not_sent_confirmed"
    pending["transport_phase"] = transport_phase
    pending["http_request_sent"] = explicit_rejection
    if explicit_rejection:
        pending["http_status_code"] = http_status_code
    pending["failure_evidence_run_id"] = run_id
    pending["recovery_note"] = "Verified Telegram rejection or pre-request failure; no Quran verses were recorded."
    _write_json(pending_path, pending)


def reserve_attempt(
    pending_path: Path,
    history_path: Path,
    batch_path: Path,
    audio_report_path: Path,
    preview_report_path: Path,
) -> dict:
    guard_no_pending(pending_path)
    history = _read_json(history_path, {"schema_version": 1, "ayah_references": [], "deliveries": []})
    if history.get("schema_version") != 1 or not isinstance(history.get("ayah_references"), list) or not isinstance(history.get("deliveries", []), list):
        raise ValueError("Quran delivery history is malformed or unsupported.")

    batch = _read_json(batch_path, {})
    audio_report = _read_json(audio_report_path, {})
    preview_report = _read_json(preview_report_path, {})
    items = preview_report.get("items", [])
    if preview_report.get("preview_count") != 1 or preview_report.get("auto_publish") is not False or len(items) != 1:
        raise ValueError("Reservation requires exactly one review-only preview and disabled auto-publishing.")

    candidate_id = items[0].get("candidate_id")
    preview_item = items[0]
    if preview_item.get("review_only") is not True:
        raise ValueError("Reservation requires a review-only preview.")
    preview_duration = preview_item.get("duration_seconds")
    audio_items = [p for p in audio_report.get("items", []) if p.get("candidate_id") == candidate_id]
    if len(audio_items) != 1:
        raise ValueError("Could not match exactly one preview and audio report item.")
    audio_item = audio_items[0]
    source_candidate_id = audio_item.get("source_candidate_id", candidate_id)
    if preview_item.get("source_candidate_id", source_candidate_id) != source_candidate_id:
        raise ValueError("Preview source candidate does not match its audio report.")
    passages = [p for p in batch.get("passages", []) if p.get("candidate_id") == source_candidate_id]
    if len(passages) != 1:
        raise ValueError("Could not match exactly one source passage for the selected audio part.")
    passage = passages[0]
    if not str(audio_item.get("status", "")).startswith("audio_prepared"):
        raise ValueError("Cannot reserve a passage without prepared audio.")
    audio_duration = audio_item.get("duration_seconds")

    source_verses = passage.get("verses", [])
    selected = audio_item.get("selected_verses")
    if (
        not isinstance(selected, list) or not selected
        or any(isinstance(n, bool) or not isinstance(n, int) for n in selected)
        or selected != [int(v["ayah"]) for v in source_verses[:len(selected)]]
        or selected != list(range(selected[0], selected[0] + len(selected)))
    ):
        raise ValueError("Reserved ayahs must be a non-empty contiguous prefix of the source passage.")
    allowed_seconds = delivery_duration_limit_seconds(selected)
    if not isinstance(preview_duration, (int, float)) or preview_duration <= 0 or preview_duration > allowed_seconds:
        raise ValueError(f"Preview duration must be positive and no longer than {allowed_seconds:g} seconds.")
    if not isinstance(audio_duration, (int, float)) or audio_duration <= 0 or audio_duration > allowed_seconds:
        raise ValueError(f"Prepared audio duration must be positive and no longer than {allowed_seconds:g} seconds.")
    refs = [str(v.get("reference", "")) for v in source_verses[:len(selected)]]
    if len(refs) != len(selected) or any(not ref or ":" not in ref for ref in refs):
        raise ValueError("Every reserved ayah must have an exact surah:ayah reference.")
    selected_reciter = audio_item.get("selected_reciter", MAHER)
    if set(refs).intersection(get_reciter_ayah_references(history, selected_reciter)):
        raise ValueError(f"Refusing to reserve ayahs already delivered by {selected_reciter}.")

    pending = {
        "schema_version": 1,
        "status": "sending_or_outcome_unknown",
        "candidate_id": candidate_id,
        "source_candidate_id": source_candidate_id,
        "surah_number": passage.get("surah_number"),
        "selected_verses": selected,
        "selected_reciter": selected_reciter,
        "ayah_references": refs,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "reservation_run_id": int(os.environ["GITHUB_RUN_ID"]) if os.environ.get("GITHUB_RUN_ID", "").isdigit() and int(os.environ["GITHUB_RUN_ID"]) > 0 else None,
        "recovery_note": "Do not resend automatically. Reconcile against the Telegram chat before clearing this reservation.",
    }
    _write_json(pending_path, pending)
    return pending


def finalize_attempt(
    pending_path: Path,
    history_path: Path,
    batch_path: Path,
    audio_report_path: Path,
    candidate_id: str,
) -> dict:
    pending = _read_json(pending_path)
    if not isinstance(pending, dict) or pending.get("candidate_id") != candidate_id:
        raise RuntimeError("No matching pending Telegram reservation; refusing to record delivery.")
    history = _read_json(history_path, {"schema_version": 1, "ayah_references": [], "deliveries": []})
    batch = _read_json(batch_path, {})
    audio_report = _read_json(audio_report_path, {})
    audio_items = [p for p in audio_report.get("items", []) if p.get("candidate_id") == candidate_id]
    if len(audio_items) != 1:
        raise ValueError("Could not identify exactly one reserved audio report item.")
    audio_item = audio_items[0]
    source_candidate_id = audio_item.get("source_candidate_id", candidate_id)
    if pending.get("source_candidate_id", source_candidate_id) != source_candidate_id:
        raise ValueError("Pending reservation source candidate no longer matches the audio report.")
    passages = [p for p in batch.get("passages", []) if p.get("candidate_id") == source_candidate_id]
    if len(passages) != 1:
        raise ValueError("Could not identify exactly one source passage for the reserved audio.")
    if pending.get("selected_verses") != audio_item.get("selected_verses"):
        raise ValueError("Pending reservation ayahs no longer match the selected audio ayahs.")
    if pending.get("selected_reciter", MAHER) != audio_item.get("selected_reciter", MAHER):
        raise ValueError("Pending reservation reciter no longer matches the selected audio.")
    if pending.get("ayah_references") != [
        str(v.get("reference", "")) for v in passages[0].get("verses", [])[:len(pending.get("selected_verses", []))]
    ]:
        raise ValueError("Pending reservation no longer matches the source candidate.")
    from record_quran_delivery import record_delivery, save_history
    record_delivery(
        history, passages[0], pending["selected_verses"],
        selected_reciter=audio_item.get("selected_reciter", "Maher Al-Muaiqly"),
    )
    save_history(history, history_path)
    pending_path.unlink()
    return history


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    guard = sub.add_parser("guard")
    guard.add_argument("--pending", type=Path, required=True)
    guard.add_argument("--history", type=Path)
    reserve = sub.add_parser("reserve")
    reserve.add_argument("--pending", type=Path, required=True)
    reserve.add_argument("--history", type=Path, required=True)
    reserve.add_argument("--batch", type=Path, required=True)
    reserve.add_argument("--audio-report", type=Path, required=True)
    reserve.add_argument("--preview-report", type=Path, required=True)
    finalize = sub.add_parser("finalize")
    finalize.add_argument("--pending", type=Path, required=True)
    finalize.add_argument("--history", type=Path, required=True)
    finalize.add_argument("--batch", type=Path, required=True)
    finalize.add_argument("--audio-report", type=Path, required=True)
    finalize.add_argument("--candidate-id", required=True)
    args = parser.parse_args()

    if args.command == "guard":
        guard_no_pending(args.pending, args.history)
    elif args.command == "reserve":
        attempt = reserve_attempt(args.pending, args.history, args.batch, args.audio_report, args.preview_report)
        print(f"Reserved {attempt['candidate_id']} ({len(attempt['ayah_references'])} ayahs) before Telegram send.")
    else:
        history = finalize_attempt(args.pending, args.history, args.batch, args.audio_report, args.candidate_id)
        print(f"Confirmed Telegram delivery recorded; {len(history['ayah_references'])} total ayahs protected from reuse.")


if __name__ == "__main__":
    main()
