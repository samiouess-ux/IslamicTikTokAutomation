"""Safety checks for staged Islamic background additions."""
import json
import unittest
from pathlib import Path

from src.background_rotation import load_eligible_backgrounds


class BackgroundAdditionReviewTests(unittest.TestCase):
    def test_twelve_new_candidates_are_separate_and_fail_closed(self):
        catalog = json.loads(Path("data/background_additions_review.json").read_text(encoding="utf-8"))
        self.assertEqual(len(catalog["candidates"]), 12)
        self.assertIn("not production-enabled", catalog["purpose"])
        self.assertIn("not active in the renderer", catalog["activation_policy"])
        ids = [item["id"] for item in catalog["candidates"]]
        self.assertEqual(len(ids), len(set(ids)))
        resolved = [item for item in catalog["candidates"] if item["direct_video_url"]]
        unresolved = [item for item in catalog["candidates"] if not item["direct_video_url"]]
        self.assertEqual(len(resolved), 11)
        self.assertTrue(all(item["direct_video_url"].startswith("https://videos.pexels.com/") for item in resolved))
        self.assertEqual(len(unresolved), 1)
        self.assertEqual(
            {item["id"] for item in unresolved},
            {"pixabay-chain-dome-rock-131292"},
        )
        for item in catalog["candidates"]:
            self.assertTrue(item["source_page_url"].startswith(("https://www.pexels.com/", "https://pixabay.com/")))
            if item["id"] == "pixabay-chain-dome-rock-131292":
                self.assertFalse(item["approved"])
                self.assertFalse(item["user_approved"])
                self.assertFalse(item["download_verified"])
            else:
                self.assertTrue(item["approved"])
                self.assertTrue(item["user_approved"])
                if item["id"].startswith("pexels-mosque-") or item["id"] == "pexels-waterfall-forest-12110531":
                    self.assertTrue(item["direct_video_url"])
                    self.assertFalse(item["download_verified"])
                else:
                    self.assertFalse(item["download_verified"])

    def test_all_approved_production_candidates_are_verified_and_eligible(self):
        catalog = json.loads(Path("data/background_candidates.json").read_text(encoding="utf-8"))
        candidates = catalog["candidates"]
        entries = {item["id"] for item in candidates}
        original_ids = {
            "pexels-ocean-shore-35036280",
            "pexels-mountain-lake-37675265",
            "pexels-sunset-sky-35477402",
            "pexels-mountain-bridge-5903759",
        }
        self.assertTrue(original_ids.issubset(entries))

        permanently_rejected_id = "pexels-illuminated-mosque-aerial-night-30963441"
        rejected = next(item for item in candidates if item["id"] == permanently_rejected_id)
        self.assertIs(rejected.get("rejected"), True)
        self.assertIs(rejected.get("approved"), False)
        self.assertIs(rejected.get("user_approved"), False)
        self.assertIn("never re-add or use", rejected.get("rejection_reason", ""))

        # Approved landscape clips remain in the catalog for provenance,
        # but the production rotation only accepts verified 9:16 portrait clips.
        for item in candidates:
            if item["id"] == permanently_rejected_id or item.get("aspect_ratio") != "9:16":
                continue
            self.assertTrue(item.get("approved") is True, item["id"])
            self.assertTrue(item.get("user_approved") is True, item["id"])
            self.assertTrue(item.get("download_verified") is True, item["id"])

        eligible_ids = {
            item["id"] for item in load_eligible_backgrounds(Path("data/background_candidates.json"))
        }
        expected_eligible_ids = {
            item["id"] for item in candidates
            if item.get("approved") is True
            and item.get("user_approved") is True
            and item.get("download_verified") is True
            and item.get("aspect_ratio") == "9:16"
            and isinstance(item.get("direct_video_url"), str)
            and item["direct_video_url"].startswith("https://")
            and isinstance(item.get("source_page_url"), str)
            and item["source_page_url"].startswith("https://")
        }
        self.assertEqual(eligible_ids, expected_eligible_ids)
        self.assertNotIn(permanently_rejected_id, eligible_ids)
        self.assertEqual(len(eligible_ids), 27)  # expanded approved and verified catalog


if __name__ == "__main__":
    unittest.main()
