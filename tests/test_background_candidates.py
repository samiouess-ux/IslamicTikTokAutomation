"""Safety checks for staged and approved background candidates."""
import json
import re
import unittest
from pathlib import Path

from src.background_rotation import load_eligible_backgrounds


class BackgroundCandidateTests(unittest.TestCase):
    def test_all_candidates_have_matching_pexels_direct_mp4_sources(self):
        catalog = json.loads(Path("data/background_candidates.json").read_text(encoding="utf-8"))
        candidates = catalog["candidates"]
        self.assertGreaterEqual(len(candidates), 17)
        ids = [item["id"] for item in candidates]
        self.assertEqual(len(ids), len(set(ids)))

        original_ids = {
            "pexels-ocean-shore-35036280",
            "pexels-mountain-lake-37675265",
            "pexels-sunset-sky-35477402",
            "pexels-mountain-bridge-5903759",
        }
        original = [item for item in candidates if item["id"] in original_ids]
        additions = [item for item in candidates if item["id"] not in original_ids]
        self.assertEqual(len(original), 4)
        self.assertGreaterEqual(len(additions), 13)

        for item in candidates:
            source_id = item["id"].rsplit("-", 1)[-1]
            url = item.get("direct_video_url")
            self.assertIn(source_id, item["source_page_url"])
            if item.get("download_verified") is True:
                self.assertIsInstance(url, str)
                self.assertTrue(url.startswith("https://videos.pexels.com/video-files/"))
                self.assertRegex(url, rf"/video-files/{re.escape(source_id)}/[^/]+\.mp4$")
                if item.get("rejected") is not True:
                    self.assertIs(item.get("approved"), True)
                    self.assertIs(item.get("user_approved"), True)
            else:
                self.assertIsNone(url)
                self.assertIs(item.get("approved"), False)
                self.assertIs(item.get("user_approved"), False)

    def test_two_new_candidates_are_approved_and_eligible(self):
        catalog = json.loads(Path("data/background_candidates.json").read_text(encoding="utf-8"))
        approved_ids = {
            "pexels-mosque-architecture-28899957",
            "pexels-ancient-mosque-architecture-36628576",
        }
        entries = {item["id"]: item for item in catalog["candidates"]}
        self.assertTrue(approved_ids.issubset(entries))
        for asset_id in approved_ids:
            item = entries[asset_id]
            self.assertTrue(item["approved"])
            self.assertTrue(item["user_approved"])
            self.assertTrue(item["download_verified"])
            self.assertEqual(item["aspect_ratio"], "9:16")
            self.assertTrue(item["direct_video_url"].startswith("https://"))

        eligible_ids = {
            item["id"] for item in load_eligible_backgrounds(Path("data/background_candidates.json"))
        }
        self.assertTrue(approved_ids.issubset(eligible_ids))

    def test_five_newly_approved_candidates_are_eligible_and_no_pending_candidate_leaks(self):
        catalog = json.loads(Path("data/background_candidates.json").read_text(encoding="utf-8"))
        eligible_ids = {
            item["id"] for item in load_eligible_backgrounds(Path("data/background_candidates.json"))
        }
        newly_approved_ids = {
            "pexels-snowy-mosque-minarets-35876538",
            "pexels-empty-mosque-interior-34193213",
            "pexels-modern-mosque-interior-35081871",
            "pexels-forest-waterfall-32464042",
        }
        rejected_id = "pexels-illuminated-mosque-aerial-night-30963441"
        entries = {item["id"]: item for item in catalog["candidates"]}
        self.assertTrue(newly_approved_ids.issubset(entries))
        self.assertIn(rejected_id, entries)
        self.assertTrue(newly_approved_ids.issubset(eligible_ids))
        self.assertNotIn(rejected_id, eligible_ids)
        self.assertIs(entries[rejected_id].get("rejected"), True)
        self.assertIn("never re-add or use", entries[rejected_id].get("rejection_reason", ""))
        for asset_id in newly_approved_ids:
            item = entries[asset_id]
            self.assertTrue(item.get("approved") is True)
            self.assertTrue(item.get("user_approved") is True)
            self.assertTrue(item.get("download_verified") is True)
            self.assertEqual(item.get("aspect_ratio"), "9:16")

        pending = [
            item for item in catalog["candidates"]
            if not (
                item.get("approved") is True
                and item.get("user_approved") is True
                and item.get("download_verified") is True
            )
        ]
        self.assertTrue(all(item["id"] not in eligible_ids for item in pending))


if __name__ == "__main__":
    unittest.main()
