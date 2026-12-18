import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from quran_delivery_attempt import (
    delivery_duration_limit_seconds,
    guard_no_pending,
    reserve_attempt,
    finalize_attempt,
)


class QuranDeliveryAttemptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.pending = self.root / "pending.json"
        self.history = self.root / "history.json"
        self.batch = self.root / "batch.json"
        self.audio = self.root / "audio.json"
        self.preview = self.root / "preview.json"
        self.source_candidate_id = "quran_s011_001_003"
        self.candidate_id = "quran_s011_001_003_part_001"
        passage = {
            "candidate_id": self.source_candidate_id,
            "surah_number": 11,
            "verses": [{"ayah": n, "reference": f"11:{n}"} for n in range(1, 4)],
        }
        self.batch.write_text(json.dumps({"passages": [passage]}), encoding="utf-8")
        self.audio.write_text(json.dumps({"items": [{
            "candidate_id": self.candidate_id,
            "source_candidate_id": self.source_candidate_id,
            "status": "audio_prepared",
            "selected_verses": [1, 2],
            "duration_seconds": 32.0,
        }]}), encoding="utf-8")
        self.preview.write_text(json.dumps({
            "preview_count": 1,
            "auto_publish": False,
            "items": [{"candidate_id": self.candidate_id, "source_candidate_id": self.source_candidate_id,
                       "file": "preview.mp4", "duration_seconds": 32.0, "review_only": True}],
        }), encoding="utf-8")
        self.history.write_text(json.dumps({
            "schema_version": 1, "ayah_references": [], "deliveries": []
        }), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def reserve(self):
        return reserve_attempt(self.pending, self.history, self.batch, self.audio, self.preview)

    def test_shared_delivery_limit_is_60_seconds_for_one_ayah(self):
        self.assertEqual(delivery_duration_limit_seconds([17]), 60.0)

    def test_shared_delivery_limit_is_60_seconds_for_multiple_ayahs(self):
        self.assertEqual(delivery_duration_limit_seconds([17, 18]), 60.0)

    def test_shared_delivery_limit_rejects_empty_selection(self):
        with self.assertRaisesRegex(ValueError, "at least one selected ayah"):
            delivery_duration_limit_seconds([])

    def test_reserves_exact_selected_ayahs_before_send(self):
        pending = self.reserve()
        self.assertEqual(pending["ayah_references"], ["11:1", "11:2"])
        self.assertTrue(self.pending.exists())
        self.assertEqual(json.loads(self.history.read_text())["ayah_references"], [])

    def test_reservation_accepts_multi_ayah_preview_up_to_60_seconds(self):
        audio = json.loads(self.audio.read_text(encoding="utf-8"))
        audio["items"][0]["duration_seconds"] = 55.129
        self.audio.write_text(json.dumps(audio), encoding="utf-8")
        preview = json.loads(self.preview.read_text(encoding="utf-8"))
        preview["items"][0]["duration_seconds"] = 55.129
        self.preview.write_text(json.dumps(preview), encoding="utf-8")
        pending = self.reserve()
        self.assertEqual(pending["selected_verses"], [1, 2])

    def test_reservation_accepts_single_complete_ayah_up_to_60_seconds(self):
        audio = json.loads(self.audio.read_text(encoding="utf-8"))
        audio["items"][0]["selected_verses"] = [1]
        audio["items"][0]["duration_seconds"] = 46.733
        self.audio.write_text(json.dumps(audio), encoding="utf-8")
        preview = json.loads(self.preview.read_text(encoding="utf-8"))
        preview["items"][0]["duration_seconds"] = 46.733
        self.preview.write_text(json.dumps(preview), encoding="utf-8")
        pending = self.reserve()
        self.assertEqual(pending["selected_verses"], [1])
        self.assertEqual(pending["ayah_references"], ["11:1"])

    def test_reservation_rejects_multi_ayah_audio_over_60_seconds(self):
        audio = json.loads(self.audio.read_text(encoding="utf-8"))
        audio["items"][0]["duration_seconds"] = 60.001
        self.audio.write_text(json.dumps(audio), encoding="utf-8")
        preview = json.loads(self.preview.read_text(encoding="utf-8"))
        preview["items"][0]["duration_seconds"] = 60.001
        self.preview.write_text(json.dumps(preview), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "no longer than 60 seconds"):
            self.reserve()
        self.assertFalse(self.pending.exists())

    def test_guard_reconciles_confirmed_telegram_message_and_unblocks_next_run(self):
        self.pending.write_text(json.dumps({
            "schema_version": 1,
            "status": "telegram_confirmed",
            "candidate_id": "quran_s089_001_030_part_001",
            "surah_number": 89,
            "selected_verses": list(range(1, 14)),
            "ayah_references": [f"89:{n}" for n in range(1, 14)],
            "telegram_message_id": 456,
            "telegram_confirmed_at_utc": "2026-12-03T11:13:00+00:00",
        }), encoding="utf-8")
        guard_no_pending(self.pending, self.history)
        self.assertFalse(self.pending.exists())
        saved = json.loads(self.history.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["ayah_references"]), 13)
        self.assertEqual(saved["deliveries"][0]["telegram_message_id"], 456)
        guard_no_pending(self.pending, self.history)


    def test_guard_releases_verified_handler_initialization_failure(self):
        self.pending.write_text(json.dumps({
            "schema_version": 1,
            "status": "not_sent_confirmed",
            "candidate_id": "quran_s031_001_034_part_001",
            "surah_number": 31,
            "selected_verses": [1, 2, 3, 4, 5],
            "ayah_references": [f"31:{n}" for n in range(1, 6)],
            "transport_phase": "handler_initialization_before_http_request",
            "reservation_run_id": 47220204448,
            "http_request_sent": False,
            "failure_evidence_run_id": 47220204448,
        }), encoding="utf-8")
        guard_no_pending(self.pending, self.history)
        self.assertFalse(self.pending.exists())
        saved = json.loads(self.history.read_text(encoding="utf-8"))
        self.assertEqual(saved["ayah_references"], [])


    def test_guard_releases_verified_tls_pre_request_failure(self):
        self.pending.write_text(json.dumps({
            "schema_version": 1,
            "status": "not_sent_confirmed",
            "candidate_id": "quran_s051_034_060_part_001",
            "surah_number": 51,
            "selected_verses": [34, 35, 36, 37, 38, 39],
            "ayah_references": [f"51:{n}" for n in range(34, 40)],
            "transport_phase": "tls_handshake_before_http_request",
            "reservation_run_id": 48967079569,
            "http_request_sent": False,
            "failure_evidence_run_id": 48967079569,
        }), encoding="utf-8")
        guard_no_pending(self.pending, self.history)
        self.assertFalse(self.pending.exists())
        saved = json.loads(self.history.read_text(encoding="utf-8"))
        self.assertEqual(saved["ayah_references"], [])


    def test_guard_refuses_not_sent_evidence_from_another_run(self):
        self.pending.write_text(json.dumps({
            "schema_version": 1,
            "status": "not_sent_confirmed",
            "candidate_id": "quran_s031_001_034_part_001",
            "reservation_run_id": 100,
            "transport_phase": "tls_handshake_before_http_request",
            "http_request_sent": False,
            "failure_evidence_run_id": 101,
        }), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "matching, verified run evidence"):
            guard_no_pending(self.pending, self.history)
        self.assertTrue(self.pending.exists())


    def test_guard_refuses_not_sent_record_without_proof(self):
        self.pending.write_text(json.dumps({
            "schema_version": 1,
            "status": "not_sent_confirmed",
            "candidate_id": "quran_s031_001_034_part_001",
            "reservation_run_id": 100,
            "http_request_sent": False,
            "failure_evidence_run_id": 100,
        }), encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "matching, verified run evidence"):
            guard_no_pending(self.pending, self.history)
        self.assertTrue(self.pending.exists())

    def test_guard_releases_http_rejection_with_matching_run_id(self):
        self.pending.write_text(json.dumps({
            "schema_version": 1,
            "status": "not_sent_confirmed",
            "candidate_id": "quran_s031_001_034_part_001",
            "reservation_run_id": 100,
            "http_status_code": 429,
            "http_request_sent": True,
            "failure_evidence_run_id": 100,
        }), encoding="utf-8")
        guard_no_pending(self.pending, self.history)
        self.assertFalse(self.pending.exists())

    def test_existing_pending_attempt_blocks_another_send(self):
        self.reserve()
        with self.assertRaisesRegex(RuntimeError, "Unresolved Telegram"):
            guard_no_pending(self.pending)
        with self.assertRaisesRegex(RuntimeError, "Unresolved Telegram"):
            self.reserve()

    def test_confirmed_finalize_records_history_and_clears_pending(self):
        audio = json.loads(self.audio.read_text(encoding="utf-8"))
        audio["items"][0]["selected_reciter"] = "Yasser Al-Dosari"
        self.audio.write_text(json.dumps(audio), encoding="utf-8")
        pending = self.reserve()
        self.assertEqual(pending["selected_reciter"], "Yasser Al-Dosari")
        result = finalize_attempt(
            self.pending, self.history, self.batch, self.audio, self.candidate_id
        )
        self.assertEqual(result["ayah_references"], ["11:1", "11:2"])
        self.assertEqual(result["deliveries"][0]["selected_reciter"], "Yasser Al-Dosari")
        self.assertFalse(self.pending.exists())

    def test_finalize_wrong_candidate_keeps_pending(self):
        self.reserve()
        with self.assertRaisesRegex(RuntimeError, "No matching pending"):
            finalize_attempt(self.pending, self.history, self.batch, self.audio, "wrong")
        self.assertTrue(self.pending.exists())

    def test_reservation_rejects_ayah_already_delivered_by_same_reciter(self):
        audio = json.loads(self.audio.read_text(encoding="utf-8"))
        audio["items"][0]["selected_reciter"] = "Yasser Al-Dosari"
        self.audio.write_text(json.dumps(audio), encoding="utf-8")
        self.history.write_text(json.dumps({
            "schema_version": 1, "ayah_references": ["11:1"],
            "deliveries": [{"selected_reciter": "Yasser Al-Dosari", "ayah_references": ["11:1"]}]
        }), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "already delivered by"):
            self.reserve()
        self.assertFalse(self.pending.exists())

    def test_reservation_allows_yasser_to_repeat_maher_ayahs(self):
        audio = json.loads(self.audio.read_text(encoding="utf-8"))
        audio["items"][0]["selected_reciter"] = "Yasser Al-Dosari"
        self.audio.write_text(json.dumps(audio), encoding="utf-8")
        self.history.write_text(json.dumps({
            "schema_version": 1, "ayah_references": ["11:1"],
            "deliveries": [{"selected_reciter": "Maher Al-Muaiqly", "ayah_references": ["11:1"]}]
        }), encoding="utf-8")
        pending = self.reserve()
        self.assertEqual(pending["selected_reciter"], "Yasser Al-Dosari")


if __name__ == "__main__":
    unittest.main()
