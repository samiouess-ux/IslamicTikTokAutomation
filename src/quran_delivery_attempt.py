"""Fail-closed reservation ledger for Telegram Quran video delivery.

A reservation is committed to the active Git branch before calling Telegram.
If the outcome is ambiguous, the pending file remains and later sends are blocked.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from build_yasser_short_surah_replay import (
    REPLAY_MODE, REPLAY_ALLOWLIST_VERSION, YASSER_SHORT_SURAH_REPLAY_ALLOWLIST,
)
from reciter_delivery_history import may_replay_for_reciter


def _read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def delivery_duration_limit_seconds(
    selected_verses: list[int], *, reviewed_semantic_passage: bool = False,
    full_surah_replay: bool = False,
) -> float | None:
    """Return 60s for ordinary clips; approved complete passages have no time cap."""
    if not isinstance(selected_verses, list) or not selected_verses:
        raise ValueError("Delivery duration requires at least one selected ayah.")
    return None if (reviewed_semantic_passage or full_surah_replay) else 60.0


def guard_no_pending(pending_path: Path, history_path: Path | None = None) -> None:
    if not pending_path.exists():
        return
    pending = _read_json(pending_path, {})
    if isinstance(pending, dict) and pending.get("status") == "not_sent_confirmed":
        # A recorded failure before the HTTP request was sent is safe to release.
        # Require explicit transport-phase evidence; never infer this from a generic timeout.
        if (
            pending.get("transport_phase") not in {
                "tls_handshake_before_http_request",
                "handler_initialization_before_http_request",
            }
            or pending.get("http_request_sent") is not False
            or not isinstance(pending.get("failure_evidence_run_id"), int)
            or pending.get("failure_evidence_run_id") <= 0
        ):
            raise RuntimeError("Not-sent recovery record lacks verified pre-request evidence; manual reconciliation required.")
        pending_path.unlink()
        print(
            f"Released unsent Telegram reservation {pending.get('candidate_id')} "
            f"after verified TLS handshake failure (run {pending.get('failure_evidence_run_id')}); "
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
        replay_mode = pending.get("replay_mode")
        replay_version = pending.get("replay_allowlist_version")
        if replay_mode == REPLAY_MODE:
            surah = pending.get("surah_number")
            allowlist_entry = YASSER_SHORT_SURAH_REPLAY_ALLOWLIST.get(surah)
            expected_count = pending.get("expected_ayah_count")
            expected_refs = [f"{surah}:{number}" for number in range(1, expected_count + 1)] if isinstance(expected_count, int) else []
            if (
                replay_version != REPLAY_ALLOWLIST_VERSION
                or pending.get("selected_reciter") != "Yasser Al-Dosari"
                or allowlist_entry is None
                or expected_count != allowlist_entry[1]
                or pending.get("selected_verses") != list(range(1, expected_count + 1))
                or refs != expected_refs
                or not may_replay_for_reciter(
                    history, refs, "Yasser Al-Dosari", allow_other_reciter_replay=True
                )
            ):
                raise RuntimeError("Confirmed replay pending record is invalid or overlaps Yasser history; manual reconciliation required.")
            history["ayah_references"].extend(
                reference for reference in refs if reference not in history["ayah_references"]
            )
        else:
            if replay_version is not None or set(refs).intersection(history["ayah_references"]):
                raise RuntimeError("Confirmed pending ayahs overlap delivery history; manual reconciliation required.")
            history["ayah_references"].extend(refs)
        history["deliveries"].append({
            "candidate_id": pending.get("candidate_id"),
            "surah_number": pending.get("surah_number"),
            "selected_verses": pending.get("selected_verses"),
            "selected_reciter": pending.get("selected_reciter", "Maher Al-Muaiqly"),
            "semantic_boundary_id": pending.get("semantic_boundary_id"),
            "semantic_boundary_manifest_version": pending.get("semantic_boundary_manifest_version"),
            "replay_mode": replay_mode,
            "replay_allowlist_version": replay_version,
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


def reserve_attempt(
    pending_path: Path,
    history_path: Path,
    batch_path: Path,
    audio_report_path: Path,
    preview_report_path: Path,
) -> dict:
    guard_no_pending(pending_path)
    history = _read_json(history_path, {"schema_version": 1, "ayah_references": [], "deliveries": []})
    if history.get("schema_version") != 1 or not isinstance(history.get("ayah_references"), list):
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
    semantic_boundary_id = audio_item.get("semantic_boundary_id")
    semantic_boundary_version = audio_item.get("semantic_boundary_manifest_version")
    reviewed_semantic_passage = (
        audio_item.get("selected_reciter") == "Yasser Al-Dosari"
        and isinstance(semantic_boundary_id, str) and bool(semantic_boundary_id.strip())
        and semantic_boundary_version == 1
        and preview_item.get("selected_reciter") == "Yasser Al-Dosari"
        and preview_item.get("semantic_boundary_id") == semantic_boundary_id
        and preview_item.get("semantic_boundary_manifest_version") == semantic_boundary_version
    )
    full_surah_replay = (
        audio_item.get("replay_mode") == REPLAY_MODE
        and audio_item.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
        and preview_item.get("replay_mode") == REPLAY_MODE
        and preview_item.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
        and batch.get("batch_mode") == REPLAY_MODE
        and batch.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
        and audio_item.get("selected_reciter") == "Yasser Al-Dosari"
        and preview_item.get("selected_reciter") == "Yasser Al-Dosari"
        and passage.get("replay_mode") == REPLAY_MODE
        and passage.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
    )

    source_verses = passage.get("verses", [])
    selected = audio_item.get("selected_verses")
    if (
        not isinstance(selected, list) or not selected
        or any(isinstance(n, bool) or not isinstance(n, int) for n in selected)
        or selected != [int(v["ayah"]) for v in source_verses[:len(selected)]]
        or selected != list(range(selected[0], selected[0] + len(selected)))
    ):
        raise ValueError("Reserved ayahs must be a non-empty contiguous prefix of the source passage.")
    if full_surah_replay:
        surah = int(passage.get("surah_number", 0))
        allowlist_entry = YASSER_SHORT_SURAH_REPLAY_ALLOWLIST.get(surah)
        expected_count = passage.get("expected_ayah_count")
        full_numbers = list(range(1, expected_count + 1)) if isinstance(expected_count, int) else []
        if (
            allowlist_entry is None or expected_count != allowlist_entry[1]
            or [int(v["ayah"]) for v in source_verses] != full_numbers
            or selected != full_numbers
            or selected != audio_item.get("requested_verses")
            or selected != preview_item.get("verses")
        ):
            raise ValueError("Yasser short-surah replay must reserve the exact complete allowlisted surah.")
    elif audio_item.get("replay_mode") is not None or preview_item.get("replay_mode") is not None:
        raise ValueError("Replay markers are invalid or incomplete; refusing reservation.")
    if reviewed_semantic_passage and (
        selected != audio_item.get("requested_verses")
        or selected != preview_item.get("verses")
    ):
        raise ValueError("Yasser semantic passage must be delivered in full without a partial prefix.")
    allowed_seconds = delivery_duration_limit_seconds(
        selected, reviewed_semantic_passage=reviewed_semantic_passage,
        full_surah_replay=full_surah_replay,
    )
    if (not isinstance(preview_duration, (int, float)) or preview_duration <= 0
            or (allowed_seconds is not None and preview_duration > allowed_seconds)):
        limit_text = "no duration cap for a reviewed semantic passage" if allowed_seconds is None else f"no longer than {allowed_seconds:g} seconds"
        raise ValueError(f"Preview duration must be positive and {limit_text}.")
    if (not isinstance(audio_duration, (int, float)) or audio_duration <= 0
            or (allowed_seconds is not None and audio_duration > allowed_seconds)):
        limit_text = "no duration cap for a reviewed semantic passage" if allowed_seconds is None else f"no longer than {allowed_seconds:g} seconds"
        raise ValueError(f"Prepared audio duration must be positive and {limit_text}.")
    refs = [str(v.get("reference", "")) for v in source_verses[:len(selected)]]
    if len(refs) != len(selected) or any(not ref or ":" not in ref for ref in refs):
        raise ValueError("Every reserved ayah must have an exact surah:ayah reference.")
    if full_surah_replay:
        if not may_replay_for_reciter(
            history, refs, "Yasser Al-Dosari", allow_other_reciter_replay=True
        ):
            raise ValueError("Refusing to reserve ayahs already delivered by Yasser or blocked by unknown history.")
    elif set(refs).intersection(history["ayah_references"]):
        raise ValueError("Refusing to reserve ayahs already present in confirmed delivery history.")

    pending = {
        "schema_version": 1,
        "status": "sending_or_outcome_unknown",
        "candidate_id": candidate_id,
        "source_candidate_id": source_candidate_id,
        "surah_number": passage.get("surah_number"),
        "selected_verses": selected,
        "selected_reciter": audio_item.get("selected_reciter", "Maher Al-Muaiqly"),
        "semantic_boundary_id": semantic_boundary_id if reviewed_semantic_passage else None,
        "semantic_boundary_manifest_version": semantic_boundary_version if reviewed_semantic_passage else None,
        "replay_mode": REPLAY_MODE if full_surah_replay else None,
        "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION if full_surah_replay else None,
        "expected_ayah_count": passage.get("expected_ayah_count") if full_surah_replay else None,
        "ayah_references": refs,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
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
    if pending.get("selected_reciter", "Maher Al-Muaiqly") != audio_item.get("selected_reciter", "Maher Al-Muaiqly"):
        raise ValueError("Pending reservation reciter no longer matches the selected audio.")
    if (
        pending.get("semantic_boundary_id") != audio_item.get("semantic_boundary_id")
        or pending.get("semantic_boundary_manifest_version") != audio_item.get("semantic_boundary_manifest_version")
        or pending.get("replay_mode") != audio_item.get("replay_mode")
        or pending.get("replay_allowlist_version") != audio_item.get("replay_allowlist_version")
    ):
        raise ValueError("Pending reservation semantic/replay marker no longer matches the selected audio.")
    if pending.get("ayah_references") != [
        str(v.get("reference", "")) for v in passages[0].get("verses", [])[:len(pending.get("selected_verses", []))]
    ]:
        raise ValueError("Pending reservation no longer matches the source candidate.")
    from record_quran_delivery import record_delivery, save_history
    record_delivery(
        history, passages[0], pending["selected_verses"],
        selected_reciter=audio_item.get("selected_reciter", "Maher Al-Muaiqly"),
        semantic_boundary_id=audio_item.get("semantic_boundary_id"),
        semantic_boundary_manifest_version=audio_item.get("semantic_boundary_manifest_version"),
        allow_other_reciter_replay=pending.get("replay_mode") == REPLAY_MODE,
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
