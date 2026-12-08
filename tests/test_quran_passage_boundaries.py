import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from quran_passage_boundaries import (
    PassageBoundaryError,
    PassageBoundaryPending,
    select_reviewed_passage,
    validate_manifest,
)


def approved(boundary_id="al-fajr-final-address", surah=89, start=27, end=30):
    return {
        "boundary_id": boundary_id,
        "surah_number": surah,
        "start_ayah": start,
        "end_ayah": end,
        "status": "approved",
        "rationale": "Reviewed as one connected passage; fixture only.",
        "sources": ["reviewed-tafsir-reference", "saheeh-international-89-27-30"],
        "reviewer": "fixture-reviewer",
        "review_date": "2026-12-08",
    }


class PassageBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {"schema_version": 1, "passages": [approved()]}

    def test_validates_and_returns_complete_contiguous_passage(self):
        passage = validate_manifest(self.manifest)[0]
        self.assertEqual(passage.ayahs, (27, 28, 29, 30))

    def test_selects_only_when_boundary_starts_at_next_untouched_ayah(self):
        selected = select_reviewed_passage(
            self.manifest,
            surah_number=89,
            next_untouched_ayah=27,
            delivered_ayah_references=set(),
            deferred_ayah_references=set(),
        )
        self.assertEqual((selected.start_ayah, selected.end_ayah), (27, 30))

    def test_missing_or_unreviewed_boundary_fails_closed(self):
        pending = {"schema_version": 1, "passages": [{
            **approved(), "status": "pending_review", "reviewer": "", "review_date": ""
        }]}
        with self.assertRaises(PassageBoundaryPending):
            select_reviewed_passage(
                pending, surah_number=89, next_untouched_ayah=27,
                delivered_ayah_references=set(), deferred_ayah_references=set(),
            )
        with self.assertRaises(PassageBoundaryPending):
            select_reviewed_passage(
                self.manifest, surah_number=89, next_untouched_ayah=28,
                delivered_ayah_references=set(), deferred_ayah_references=set(),
            )

    def test_rejects_passage_that_reuses_delivered_or_deferred_ayah(self):
        with self.assertRaisesRegex(PassageBoundaryError, "delivered/deferred"):
            select_reviewed_passage(
                self.manifest, surah_number=89, next_untouched_ayah=27,
                delivered_ayah_references={"89:27"},
                deferred_ayah_references=set(),
            )
        with self.assertRaisesRegex(PassageBoundaryError, "delivered/deferred"):
            select_reviewed_passage(
                self.manifest, surah_number=89, next_untouched_ayah=27,
                delivered_ayah_references=set(),
                deferred_ayah_references={"89:30"},
            )

    def test_rejects_duplicate_ids_and_overlapping_ranges(self):
        with self.assertRaisesRegex(PassageBoundaryError, "Duplicate boundary_id"):
            validate_manifest({"schema_version": 1, "passages": [
                approved("same", 89, 1, 2), approved("same", 89, 3, 4)
            ]})
        with self.assertRaisesRegex(PassageBoundaryError, "Overlapping"):
            validate_manifest({"schema_version": 1, "passages": [
                approved("first", 89, 1, 3), approved("second", 89, 3, 4)
            ]})

    def test_approved_entry_requires_reviewer_and_date(self):
        bad = approved()
        bad["reviewer"] = ""
        with self.assertRaisesRegex(PassageBoundaryError, "reviewer is required"):
            validate_manifest({"schema_version": 1, "passages": [bad]})

    def test_rejects_invalid_or_noncontiguous_range_shape(self):
        bad = approved()
        bad["end_ayah"] = 26
        with self.assertRaisesRegex(PassageBoundaryError, "invalid"):
            validate_manifest({"schema_version": 1, "passages": [bad]})

    def test_live_ash_sharh_candidate_remains_pending_and_unselectable(self):
        manifest_path = Path(__file__).resolve().parents[1] / "data" / "quran_passage_boundaries.yasser.json"
        live_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        candidates = [p for p in live_manifest["passages"] if p["surah_number"] == 94]
        self.assertEqual(len(candidates), 1)
        candidate = candidates[0]
        self.assertEqual((candidate["start_ayah"], candidate["end_ayah"]), (1, 8))
        self.assertEqual(candidate["status"], "pending_review")
        self.assertTrue(candidate["sources"])
        self.assertFalse(candidate["reviewer"])
        with self.assertRaises(PassageBoundaryPending):
            select_reviewed_passage(
                live_manifest, surah_number=94, next_untouched_ayah=1,
                delivered_ayah_references=set(), deferred_ayah_references=set(),
            )

    def test_live_al_mumtahanah_candidates_cover_all_verses_but_remain_pending(self):
        manifest_path = Path(__file__).resolve().parents[1] / "data" / "quran_passage_boundaries.yasser.json"
        live_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        entries = [p for p in live_manifest["passages"] if p["surah_number"] == 60]
        self.assertEqual(
            [(p["start_ayah"], p["end_ayah"]) for p in entries],
            [(1, 3), (4, 6), (7, 9), (10, 11), (12, 12), (13, 13)],
        )
        self.assertTrue(all(p["status"] == "pending_review" for p in entries))
        self.assertEqual(
            [ayah for p in entries for ayah in range(p["start_ayah"], p["end_ayah"] + 1)],
            list(range(1, 14)),
        )
        for start, end in [(1, 3), (4, 6), (7, 9), (10, 11), (12, 12), (13, 13)]:
            with self.assertRaises(PassageBoundaryPending):
                select_reviewed_passage(
                    live_manifest, surah_number=60, next_untouched_ayah=start,
                    delivered_ayah_references=set(), deferred_ayah_references=set(),
                )

    def test_empty_manifest_is_valid_but_cannot_select_a_boundary(self):
        empty = {"schema_version": 1, "passages": []}
        self.assertEqual(validate_manifest(empty), ())
        with self.assertRaises(PassageBoundaryPending):
            select_reviewed_passage(
                empty, surah_number=89, next_untouched_ayah=27,
                delivered_ayah_references=set(), deferred_ayah_references=set(),
            )


if __name__ == "__main__":
    unittest.main()
