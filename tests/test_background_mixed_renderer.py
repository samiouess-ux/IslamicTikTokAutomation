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
    build_mixed_background_reel,
    group_scenes_evenly,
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


    def test_groups_ayah_scenes_into_five_balanced_background_intervals(self):
        ayahs = [
            {"verses": [{"number": index, "arabic": f"آية {index}", "english": "The sky and stars"}],
             "duration": 5.0}
            for index in range(1, 12)
        ]
        groups = group_scenes_evenly(ayahs, 55.0)
        self.assertEqual(len(groups), 5)
        covered = []
        for group in groups:
            for verse in group["verses"]:
                if verse["number"] not in covered:
                    covered.append(verse["number"])
        self.assertEqual(covered, list(range(1, 12)))
        durations = [group["duration"] for group in groups]
        self.assertAlmostEqual(sum(durations), 55.0, places=6)
        self.assertLessEqual(max(durations) - min(durations), 5.01)

    def test_uses_four_scenes_when_four_ayah_scenes_are_available(self):
        ayahs = [
            {"verses": [{"number": index}], "duration": 8.0}
            for index in range(1, 5)
        ]
        groups = group_scenes_evenly(ayahs, 32.0)
        self.assertEqual(len(groups), 4)
        self.assertEqual([group["duration"] for group in groups], [8.0] * 4)

    def test_two_ayahs_are_split_into_four_even_background_intervals(self):
        ayahs = [
            {"verses": [{"number": 5, "arabic": "آية خمسة", "english": "With hardship"}],
             "duration": 4.5},
            {"verses": [{"number": 6, "arabic": "آية ستة", "english": "comes ease"}],
             "duration": 5.0},
        ]
        groups = group_scenes_evenly(ayahs, 9.5)
        self.assertEqual(len(groups), 4)
        self.assertEqual([group["duration"] for group in groups], [2.375] * 4)
        self.assertAlmostEqual(sum(group["duration"] for group in groups), 9.5)
        # Ayah timing is not rewritten; background slices may reuse the same
        # verse metadata when an ayah spans more than one visual interval.
        self.assertEqual(groups[0]["verses"][0]["number"], 5)
        self.assertEqual(groups[-1]["verses"][-1]["number"], 6)

    def test_semantic_scene_match_prefers_a_relevant_approved_asset(self):
        assets = [
            {"media_type": "video", "asset_id": "mosque-video",
             "category": "mosque_interior"},
            {"media_type": "photo", "asset_id": "sea-photo",
             "tags": ["sea", "nature"]},
        ]
        scene = {"verses": [{"arabic": "وَهُوَ الَّذِي سَخَّرَ الْبَحْرَ",
                             "english": "He has subjected the sea"}],
                 "duration": 12.0}
        selected = select_scene_backgrounds(assets, 1, "semantic-key", scenes=[scene])
        self.assertEqual(selected[0]["asset_id"], "sea-photo")

    def test_rejects_invalid_group_timing(self):
        with self.assertRaisesRegex(ValueError, "positive"):
            group_scenes_evenly([{"verses": [], "duration": 0}], 1.0)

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
                    [{"duration": 0.8}, {"duration": 0.8}],
                    1.6,
                    root / "work",
                    output,
                    "mixed-test-key",
                )
            finally:
                renderer._download = original_download

            self.assertEqual(len(ids), 2)
            self.assertTrue(output.is_file())
            probe = subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height:format=duration",
                "-of", "default=noprint_wrappers=1", str(output)
            ], text=True)
            self.assertIn("width=1080", probe)
            self.assertIn("height=1920", probe)
            self.assertIn("duration=", probe)

    def test_arabic_overlay_source_has_no_legacy_dark_panel(self):
        source = (ROOT / "src" / "render_video_scenes.py").read_text(encoding="utf-8")
        self.assertNotIn("draw.rounded_rectangle(\n        (82, 320, 998, 1600)", source)
        self.assertNotIn("fill=(3, 12, 18, 148)", source)
        self.assertNotIn("fill=(18, 42, 34, 30)", source)
        self.assertIn("Image.new(\"RGBA\", (1080, 1920), (0, 0, 0, 0))", source)


if __name__ == "__main__":
    unittest.main()
