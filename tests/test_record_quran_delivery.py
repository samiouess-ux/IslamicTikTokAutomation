import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from record_quran_delivery import EMPTY, record_delivery, save_history


class DeliveryHistoryTests(unittest.TestCase):
    def candidate(self):
        return {
            "candidate_id": "quran_s011_001_123",
            "surah_number": 11,
            "verses": [
                {"ayah": n, "reference": f"11:{n}"}
                for n in range(1, 124)
            ],
        }

    def test_records_only_selected_prefix_not_entire_candidate(self):
        history = {"schema_version": 1, "ayah_references": [], "deliveries": []}
        result = record_delivery(history, self.candidate(), [1, 2], selected_reciter="Yasser Al-Dosari")
        self.assertEqual(result["ayah_references"], ["11:1", "11:2"])
        self.assertEqual(result["deliveries"][0]["selected_verses"], [1, 2])
        self.assertEqual(result["deliveries"][0]["selected_reciter"], "Yasser Al-Dosari")
        self.assertEqual(len(result["deliveries"]), 1)

    def test_rejects_non_prefix_or_non_contiguous_selection(self):
        history = {"schema_version": 1, "ayah_references": [], "deliveries": []}
        with self.assertRaisesRegex(ValueError, "contiguous prefix"):
            record_delivery(history, self.candidate(), [1, 3])

    def test_rejects_duplicate_ayah(self):
        item = {"candidate_id": "x", "surah_number": 1, "verses": [{"ayah": 1, "reference": "1:1"}]}
        history = {"schema_version": 1, "ayah_references": ["1:1"], "deliveries": []}
        with self.assertRaises(ValueError):
            record_delivery(history, item, [1])


    def test_yasser_full_surah_replay_can_reuse_maher_refs_without_duplication_in_union(self):
        from build_yasser_short_surah_replay import (
            REPLAY_MODE, REPLAY_ALLOWLIST_VERSION,
        )
        refs = [f"97:{n}" for n in range(1, 6)]
        history = {
            "schema_version": 1,
            "ayah_references": list(refs),
            "deliveries": [{
                "candidate_id": "maher-qadr",
                "surah_number": 97,
                "selected_verses": [1, 2, 3, 4, 5],
                "selected_reciter": "Maher Al-Muaiqly",
                "ayah_references": refs,
            }],
        }
        passage = {
            "candidate_id": "yasser-qadr",
            "surah_number": 97,
            "expected_ayah_count": 5,
            "replay_mode": REPLAY_MODE,
            "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
            "verses": [
                {"ayah": n, "reference": f"97:{n}"} for n in range(1, 6)
            ],
        }
        result = record_delivery(
            history, passage, [1, 2, 3, 4, 5],
            selected_reciter="Yasser Al-Dosari",
            allow_other_reciter_replay=True,
        )
        self.assertEqual(result["ayah_references"], refs)
        self.assertEqual(len(result["deliveries"]), 2)
        self.assertEqual(result["deliveries"][0]["selected_reciter"], "Maher Al-Muaiqly")
        self.assertEqual(result["deliveries"][1]["selected_reciter"], "Yasser Al-Dosari")
        self.assertEqual(result["deliveries"][1]["replay_mode"], REPLAY_MODE)

    def test_yasser_full_surah_replay_rejects_partial_or_non_allowlisted_surah(self):
        from build_yasser_short_surah_replay import (
            REPLAY_MODE, REPLAY_ALLOWLIST_VERSION,
        )
        history = {"schema_version": 1, "ayah_references": [], "deliveries": []}
        passage = {
            "candidate_id": "not-qadr",
            "surah_number": 107,
            "expected_ayah_count": 7,
            "replay_mode": REPLAY_MODE,
            "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
            "verses": [{"ayah": n, "reference": f"107:{n}"} for n in range(1, 8)],
        }
        with self.assertRaisesRegex(ValueError, "complete allowlisted"):
            record_delivery(
                history, passage, list(range(1, 8)),
                selected_reciter="Yasser Al-Dosari",
                allow_other_reciter_replay=True,
            )

    def test_yasser_full_surah_replay_rejects_own_prior_delivery(self):
        from build_yasser_short_surah_replay import (
            REPLAY_MODE, REPLAY_ALLOWLIST_VERSION,
        )
        refs = [f"97:{n}" for n in range(1, 6)]
        history = {
            "schema_version": 1,
            "ayah_references": refs,
            "deliveries": [{
                "selected_reciter": "Yasser Al-Dosari",
                "ayah_references": refs,
            }],
        }
        passage = {
            "candidate_id": "yasser-qadr",
            "surah_number": 97,
            "expected_ayah_count": 5,
            "replay_mode": REPLAY_MODE,
            "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
            "verses": [{"ayah": n, "reference": f"97:{n}"} for n in range(1, 6)],
        }
        with self.assertRaisesRegex(ValueError, "already delivered by Yasser"):
            record_delivery(
                history, passage, [1, 2, 3, 4, 5],
                selected_reciter="Yasser Al-Dosari",
                allow_other_reciter_replay=True,
            )

    def test_saved_history_is_valid_json_with_real_newline(self):
        history = {"schema_version": 1, "ayah_references": ["1:1"], "deliveries": []}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "history.json"
            save_history(history, path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), history)
            self.assertTrue(path.read_bytes().endswith(b"\n"))


if __name__ == "__main__":
    unittest.main()
