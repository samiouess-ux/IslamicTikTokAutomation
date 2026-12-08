import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from record_quran_deferred_ayahs import record_deferred_ayahs, TELEGRAM_MAX_VIDEO_BYTES


class RecordQuranDeferredAyahsTests(unittest.TestCase):
    def setUp(self):
        self.report = {
            "telegram_delivery": False,
            "auto_publish": False,
            "deferred_candidates": [{
                "candidate_id": "quran_s089_021_030_part_001",
                "surah_number": 89,
                "verses": [27, 28, 29, 30],
                "selected_reciter": "Yasser Al-Dosari",
                "status": "deferred_yasser_telegram_size_limit",
                "reason": "Complete passage exceeds Telegram upload budget.",
                "semantic_boundary_id": "reviewed-fixture-only",
                "semantic_boundary_manifest_version": 1,
            }],
        }
        self.ledger = {
            "schema_version": 1,
            "description": "Existing deferred ayahs.",
            "ayah_references": ["18:19"],
            "items": [{
                "reference": "18:19", "surah_number": 18, "ayah_number": 19,
                "status": "deferred_duration_exceeds_hard_limit",
            }],
        }

    def test_records_every_ayah_of_full_semantic_passage(self):
        ledger, added = record_deferred_ayahs(self.report, self.ledger, deferred_on="2026-12-08")
        self.assertEqual(added, 4)
        self.assertEqual(ledger["ayah_references"], ["18:19", "89:27", "89:28", "89:29", "89:30"])
        self.assertEqual([item["reference"] for item in ledger["items"][1:]],
                         ["89:27", "89:28", "89:29", "89:30"])
        self.assertTrue(all(item["maximum_allowed_bytes"] == TELEGRAM_MAX_VIDEO_BYTES
                            for item in ledger["items"][1:]))

    def test_is_idempotent_and_does_not_duplicate_existing_references(self):
        first, added_first = record_deferred_ayahs(self.report, self.ledger, deferred_on="2026-12-08")
        second, added_second = record_deferred_ayahs(self.report, first, deferred_on="2026-12-08")
        self.assertEqual(added_first, 4)
        self.assertEqual(added_second, 0)
        self.assertEqual(second["ayah_references"].count("89:27"), 1)

    def test_rejects_non_contiguous_or_partial_passage(self):
        self.report["deferred_candidates"][0]["verses"] = [27, 29, 30]
        with self.assertRaisesRegex(ValueError, "contiguous range"):
            record_deferred_ayahs(self.report, self.ledger)

    def test_rejects_missing_reviewed_boundary_id(self):
        self.report["deferred_candidates"][0]["semantic_boundary_id"] = ""
        with self.assertRaisesRegex(ValueError, "boundary ID"):
            record_deferred_ayahs(self.report, self.ledger)

    def test_rejects_non_yasser_size_deferral(self):
        self.report["deferred_candidates"][0]["selected_reciter"] = "Maher Al-Muaiqly"
        with self.assertRaisesRegex(ValueError, "belong to Yasser"):
            record_deferred_ayahs(self.report, self.ledger)

    def test_requires_review_only_report(self):
        self.report["telegram_delivery"] = True
        with self.assertRaisesRegex(ValueError, "review-only"):
            record_deferred_ayahs(self.report, self.ledger)


if __name__ == "__main__":
    unittest.main()
