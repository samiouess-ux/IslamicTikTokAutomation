"""Validate a pending Telegram not-sent recovery record before Git persistence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ALLOWED_HTTP_REJECTIONS = {400, 401, 403, 429}
ALLOWED_PRE_REQUEST_PHASES = {
    "tls_handshake_before_http_request",
    "handler_initialization_before_http_request",
}


def verify_record(pending: Any, current_run_id: int) -> tuple[bool, str]:
    if isinstance(current_run_id, bool) or not isinstance(current_run_id, int) or current_run_id <= 0:
        return False, "Invalid current GitHub run ID."
    if not isinstance(pending, dict):
        return False, "Pending record is not a JSON object."
    if pending.get("outcome_uncertain") is True:
        return False, "Pending record has a permanent uncertain-outcome marker."
    if pending.get("status") != "not_sent_confirmed":
        return False, "Pending status is not not_sent_confirmed."
    reservation_run_id = pending.get("reservation_run_id")
    evidence_run_id = pending.get("failure_evidence_run_id")
    if (
        isinstance(reservation_run_id, bool)
        or not isinstance(reservation_run_id, int)
        or reservation_run_id != current_run_id
        or isinstance(evidence_run_id, bool)
        or not isinstance(evidence_run_id, int)
        or evidence_run_id != current_run_id
    ):
        return False, "Reservation/evidence run IDs do not both match the current run."
    explicit_rejection = (
        pending.get("http_status_code") in ALLOWED_HTTP_REJECTIONS
        and pending.get("http_request_sent") is True
    )
    proven_pre_request_failure = (
        pending.get("transport_phase") in ALLOWED_PRE_REQUEST_PHASES
        and pending.get("http_request_sent") is False
    )
    if not (explicit_rejection or proven_pre_request_failure):
        return False, "Missing or unsupported proof that Telegram did not accept the send."
    return True, "Verified not_sent_confirmed record for this run."


def verify_file(path: Path, current_run_id: int) -> tuple[bool, str]:
    try:
        pending = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"Cannot read a valid pending JSON record: {exc}"
    return verify_record(pending, current_run_id)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pending", type=Path, required=True)
    parser.add_argument("--run-id", type=int, required=True)
    args = parser.parse_args()
    valid, message = verify_file(args.pending, args.run_id)
    print(message)
    return 0 if valid else 2


if __name__ == "__main__":
    raise SystemExit(main())
