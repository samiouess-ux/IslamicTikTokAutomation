"""Tests for mixed, reviewable photo/video background selection and rendering."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from background_mixed_renderer import (
    _asset_background_tags,
    build_mixed_background_reel,
    group_background_scenes,
    select_scene_backgrounds,
)


class MixedBackgroundRendererTests(unittest.TestCase):
    def _assets(self, root: Path):
        photo = root / "photo.jpg"
        Image.effect_noise((900, 1600), 100).convert("RGB").save(photo, quality=95)
        video = root / "video.mp4"
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "color=c=blue:s=360x640:r=30:d=2",
            "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)
        ], check=True)
        return [
            {"media_type": "photo", "asset_id": "photo-1", "asset_path": str(photo)},
            {"media_type": "video", "asset_id": "video-1",
             "asset_url": video.as_uri().replace("file://", "https://invalid.example/")},
        ], video


    def test_wooden_quran_stand_is_not_misclassified_as_forest(self):
        asset = {
            "media_type": "photo",
            "asset_id": "quran-wooden-stand",
            "category": "still_life",
            "description": "Quran on a wooden stand beside a warm window",
            "tags": ["quran", "prayer"],
        }
        self.assertNotIn("forest", _asset_background_tags(asset))

    def test_selector_is_deterministic_and_alternates_media_when_possible(self):
        assets = [
            {"media_type": "photo", "asset_id": "p1"},
            {"media_type": "photo", "asset_id": "p2"},
            {"media_type": "video", "asset_id": "v1"},
            {"media_type": "video", "asset_id": "v2"},
        ]
        first = select_scene_backgrounds(assets, 4, "stable-key")
        second = select_scene_backgrounds(assets, 4, "stable-key")
        self.assertEqual([x["asset_id"] for x in first], [x["asset_id"] for x in second])
        self.assertTrue(all(first[i]["media_type"] != first[i-1]["media_type"] for i in range(1, 4)))


    def test_scene_meaning_prefers_matching_landscape_over_unrelated_assets(self):
        assets = [
            {"media_type": "photo", "asset_id": "desert-photo", "tags": ["desert"]},
            {"media_type": "video", "asset_id": "mountain-video",
             "category": "nature_waterfall", "description": "Mountain waterfall and forest"},
            {"media_type": "photo", "asset_id": "mosque-photo",
             "category": "mosque_interior", "description": "Mosque interior"},
        ]
        scenes = [{"verses": [{
            "arabic": "وَٱلْجِبَالَ أَوْتَادًا",
            "english": "And the mountains as pegs."
        }]}]
        selected = select_scene_backgrounds(assets, 1, "meaning-key", scenes=scenes)
        self.assertEqual(selected[0]["asset_id"], "mountain-video")

    def test_water_meaning_prefers_water_scene_and_rotation_remains_deterministic(self):
        assets = [
            {"media_type": "photo", "asset_id": "forest", "tags": ["forest"]},
            {"media_type": "video", "asset_id": "waterfall",
             "category": "nature_waterfall", "description": "Waterfall flowing through rocks"},
            {"media_type": "photo", "asset_id": "mosque", "tags": ["mosque", "architecture"]},
        ]
        scenes = [{"verses": [{
            "arabic": "وَأَنزَلْنَا مِنَ السَّمَاءِ مَاءً",
            "english": "And We sent down rain from the sky."
        }]}]
        first = select_scene_backgrounds(assets, 1, "water-key", scenes=scenes)
        again = select_scene_backgrounds(assets, 1, "water-key", scenes=scenes)
        self.assertEqual(first[0]["asset_id"], "waterfall")
        self.assertEqual(first[0]["asset_id"], again[0]["asset_id"])



    def test_ash_sharh_ease_meaning_prefers_hopeful_sunrise(self):
        assets = [
            {"media_type": "photo", "asset_id": "sunrise",
             "category": "sky", "description": "Golden sunrise over a peaceful horizon"},
            {"media_type": "video", "asset_id": "storm",
             "category": "sky", "description": "Dark dramatic storm clouds"},
        ]
        scenes = [{"verses": [{
            "arabic": "فَإِنَّ مَعَ الْعُسْرِ يُسْرًا",
            "english": "For indeed, with hardship [will be] ease."
        }]}]
        selected = select_scene_backgrounds(assets, 1, "ash-sharh-ease", scenes=scenes)
        self.assertEqual(selected[0]["asset_id"], "sunrise")

    def test_mercy_meaning_prefers_calm_nature_without_literal_imagery(self):
        assets = [
            {"media_type": "photo", "asset_id": "serene-meadow",
             "category": "nature", "description": "Serene peaceful meadow at dawn"},
            {"media_type": "video", "asset_id": "mosque-interior",
             "category": "mosque_interior", "description": "Ornate mosque interior"},
        ]
        scenes = [{"verses": [{
            "arabic": "وَهُوَ الْغَفُورُ الرَّحِيمُ",
            "english": "And He is the Forgiving, the Merciful."
        }]}]
        selected = select_scene_backgrounds(assets, 1, "mercy-key", scenes=scenes)
        self.assertEqual(selected[0]["asset_id"], "serene-meadow")

    def test_judgment_theme_prefers_dramatic_landscape_not_literal_fire(self):
        assets = [
            {"media_type": "photo", "asset_id": "dramatic-sky",
             "category": "sky", "description": "Dramatic storm clouds over a rugged landscape"},
            {"media_type": "video", "asset_id": "bright-courtyard",
             "category": "arabesque_courtyard", "description": "Bright peaceful courtyard"},
        ]
        scenes = [{"verses": [{
            "arabic": "مَالِكِ يَوْمِ الدِّينِ",
            "english": "Master of the Day of Judgment."
        }]}]
        selected = select_scene_backgrounds(assets, 1, "solemn-key", scenes=scenes)
        self.assertEqual(selected[0]["asset_id"], "dramatic-sky")


    def test_unmatched_verse_uses_natural_fallback_instead_of_false_semantic_match(self):
        assets = [
            {"media_type": "photo", "asset_id": "natural",
             "category": "nature", "description": "Quiet green meadow"},
            {"media_type": "video", "asset_id": "studio",
             "category": "studio", "description": "Indoor studio"},
            {"media_type": "photo", "asset_id": "mosque",
             "category": "mosque_interior", "description": "Mosque interior"},
        ]
        scenes = [{"verses": [{
            "arabic": "كلمات لا تطابق موضوعاً بصرياً",
            "english": "A promise and a reminder for those who reflect."
        }]}]
        selected = select_scene_backgrounds(assets, 1, "fallback-key", scenes=scenes)
        self.assertEqual(selected[0]["asset_id"], "natural")


    def test_background_groups_limit_cuts_to_three_and_preserve_timing_and_order(self):
        scenes = [
            {"duration": 1.0, "verses": [{
                "number": number,
                "arabic": "وَأَنزَلْنَا مِنَ السَّمَاءِ مَاءً" if number <= 3 else "وَالْجِبَالَ أَوْتَادًا",
                "english": "And We sent down rain from the sky." if number <= 3 else "And the mountains as pegs."
            }]}
            for number in range(1, 9)
        ]
        grouped = group_background_scenes(scenes, max_groups=3)
        flattened = [
            int(verse["number"])
            for group in grouped
            for verse in group["verses"]
        ]
        self.assertEqual(len(grouped), 3)
        self.assertEqual(flattened, list(range(1, 9)))
        self.assertAlmostEqual(sum(group["duration"] for group in grouped), 8.0)
        self.assertTrue(all(group["duration"] > 0 for group in grouped))

    def test_background_grouping_keeps_short_videos_unchanged(self):
        scenes = [
            {"duration": 1.25, "verses": [{"number": 1, "arabic": "ماء", "english": "Water"}]},
            {"duration": 2.50, "verses": [{"number": 2, "arabic": "جبال", "english": "Mountains"}]},
        ]
        grouped = group_background_scenes(scenes, max_groups=3)
        self.assertEqual(len(grouped), 2)
        self.assertEqual([x["duration"] for x in grouped], [1.25, 2.50])

    def test_scene_count_must_match_scene_metadata(self):
        assets = [{"media_type": "photo", "asset_id": "p1"}]
        with self.assertRaisesRegex(ValueError, "Scene metadata count"):
            select_scene_backgrounds(assets, 2, "key", scenes=[{"verses": []}])

    def test_rejects_empty_assets_and_duplicate_ids(self):
        with self.assertRaisesRegex(ValueError, "No approved"):
            select_scene_backgrounds([], 1, "key")
        with self.assertRaisesRegex(ValueError, "unique"):
            select_scene_backgrounds([
                {"media_type": "photo", "asset_id": "same"},
                {"media_type": "video", "asset_id": "same"},
            ], 1, "key")

    def test_renders_photo_and_video_scenes_into_one_portrait_reel(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            assets, source_video = self._assets(root)
            assets[0]["category"] = "nature"
            assets[1]["category"] = "studio"
            assets[1]["asset_url"] = "https://invalid.example/not-used.mp4"
            # Exercise the video branch without a network dependency by patching
            # the downloader to copy the local fixture into its requested path.
            import background_mixed_renderer as renderer
            original_download = renderer._download
            renderer._download = lambda _url, destination: destination.write_bytes(source_video.read_bytes())
            try:
                output = root / "mixed.mp4"
                ids = build_mixed_background_reel(
                    assets,
                    [
                        {"duration": 0.8, "verses": [{
                            "arabic": "كلمات لا تطابق موضوعاً بصرياً",
                            "english": "A promise and a reminder for those who reflect."
                        }]},
                        {"duration": 0.8, "verses": []},
                    ],
                    1.6,
                    root / "work",
                    output,
                    "mixed-test-key",
                )
            finally:
                renderer._download = original_download

            self.assertEqual(len(ids), 2)
            self.assertTrue(output.is_file())
            report_path = root / "work" / "background_match_report.json"
            self.assertTrue(report_path.is_file())
            import json
            report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(len(report), 2)
            self.assertTrue(all(item["selection_mode"] == "natural_fallback" for item in report))
            self.assertEqual(report[0]["asset_id"], "photo-1")
            self.assertEqual(report[0]["matched_themes"], [])
            probe = subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height:format=duration",
                "-of", "default=noprint_wrappers=1", str(output)
            ], text=True)
            self.assertIn("width=1080", probe)
            self.assertIn("height=1920", probe)
            self.assertIn("duration=", probe)


if __name__ == "__main__":
    unittest.main()
