import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from audit_global_quran_passages import AuditError, audit


def complete_source():
    return {
        "schema_version": 1,
        "source": {
            "title": "Test passage index",
            "url": "https://example.invalid/source",
            "edition": "fixture-v1",
            "retrieved_at": "2026-12-08",
        },
        "surahs": [
            {
                "surah_number": number,
                "ayah_count": 2,
                "passages": [
                    {"start_ayah": 1, "end_ayah": 2, "source_locator": f"{number}:1-2"}
                ],
            }
            for number in range(1, 115)
        ],
    }


class GlobalQuranPassageAuditTests(unittest.TestCase):
    def test_audits_all_114_surahs_in_one_report(self):
        report = audit(complete_source(), set(), set())
        self.assertEqual(report["surah_count"], 114)
        self.assertEqual(len(report["surahs"]), 114)
        self.assertEqual(report["summary"]["candidate_pending_review"], 114)

    def test_passage_crossing_delivered_ayah_is_blocked(self):
        report = audit(complete_source(), {"1:1"}, set())
        row = report["surahs"][0]
        self.assertEqual(row["status"], "blocked_mid_passage")
        self.assertIsNone(row["candidate"])

    def test_next_deferred_ayah_blocks_sequence(self):
        report = audit(complete_source(), set(), {"1:1"})
        row = report["surahs"][0]
        self.assertEqual(row["status"], "blocked_deferred_ayah")
        self.assertEqual(row["next_untouched_ayah"], 1)

    def test_rejects_missing_surah(self):
        source = complete_source()
        source["surahs"].pop()
        with self.assertRaises(AuditError):
            audit(source, set(), set())

    def test_rejects_overlapping_passage_ranges(self):
        source = complete_source()
        source["surahs"][0]["passages"] = [
            {"start_ayah": 1, "end_ayah": 1, "source_locator": "1:1"},
            {"start_ayah": 1, "end_ayah": 2, "source_locator": "1:1-2"},
        ]
        with self.assertRaises(AuditError):
            audit(source, set(), set())

    def test_reports_source_gaps_instead_of_inventing_boundaries(self):
        source = complete_source()
        source["surahs"][0]["passages"] = [
            {"start_ayah": 1, "end_ayah": 1, "source_locator": "1:1"}
        ]
        report = audit(source, set(), set())
        row = report["surahs"][0]
        self.assertEqual(row["source_coverage_gaps"], [{"start_ayah": 2, "end_ayah": 2}])
        self.assertEqual(row["status"], "candidate_pending_review")

    def test_does_not_skip_an_unmapped_source_gap(self):
        source = complete_source()
        source["surahs"][0]["ayah_count"] = 3
        source["surahs"][0]["passages"] = [
            {"start_ayah": 1, "end_ayah": 1, "source_locator": "1:1"},
            {"start_ayah": 3, "end_ayah": 3, "source_locator": "1:3"},
        ]
        report = audit(source, {"1:1"}, set())
        row = report["surahs"][0]
        self.assertEqual(row["next_untouched_ayah"], 2)
        self.assertEqual(row["status"], "source_gap")
        self.assertIsNone(row["candidate"])

    def test_rejects_delivered_and_deferred_overlap(self):
        with self.assertRaises(AuditError):
            audit(complete_source(), {"1:1"}, {"1:1"})


if __name__ == "__main__":
    unittest.main()
