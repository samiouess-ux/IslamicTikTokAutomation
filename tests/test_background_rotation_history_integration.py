"""Integration test for the live renderer's cross-delivery background history."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from quran_visual_history import record_visual_delivery, recent_usage
from render_quran_review_previews import choose_background_for_ayah


class BackgroundRotationHistoryIntegrationTests(unittest.TestCase):
    def test_six_sequential_deliveries_do_not_repeat_background_ids(self):
        backgrounds = [
            {
                "id": f"background-{index:02d}",
                "background_type": "photo",
                "duration_seconds": None,
                "tags": [f"category-{index:02d}"],
            }
            for index in range(24)
        ]
        history = {"schema_version": 1, "deliveries": []}
        all_delivered_ids = set()

        for delivery_index in range(6):
            recent_ids, recent_categories, _ = recent_usage(history)
            used_in_video = set()
            sequence = []

            for _ in range(3):
                selected = choose_background_for_ayah(
                    backgrounds,
                    20.0,
                    used_in_video,
                    recent_categories,
                    recent_ids,
                )
                self.assertNotIn(selected["id"], recent_ids)
                self.assertNotIn(selected["id"], used_in_video)
                used_in_video.add(selected["id"])
                sequence.append({
                    "id": selected["id"],
                    "tags": selected["tags"],
                    "background_type": selected["background_type"],
                })

            self.assertFalse(all_delivered_ids.intersection(used_in_video))
            all_delivered_ids.update(used_in_video)
            history = record_visual_delivery(
                history,
                {
                    "preview_count": 1,
                    "items": [{
                        "candidate_id": f"candidate-{delivery_index:02d}",
                        "cover_template_id": "open_gold_brackets",
                        "background_sequence": sequence,
                    }],
                },
                telegram_confirmed=True,
            )

        self.assertEqual(len(all_delivered_ids), 18)
        recent_ids, _, _ = recent_usage(history)
        self.assertEqual(recent_ids, all_delivered_ids)


if __name__ == "__main__":
    unittest.main()
