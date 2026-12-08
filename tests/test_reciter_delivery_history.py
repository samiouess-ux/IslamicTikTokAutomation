import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from reciter_delivery_history import (
    canonical_reciter,
    may_replay_for_reciter,
    reciter_delivery_references,
)


class ReciterDeliveryHistoryTests(unittest.TestCase):
    def setUp(self):
        self.history = {
            "schema_version": 1,
            "ayah_references": ["97:1", "97:2", "107:1"],
            "deliveries": [
                {
                    "selected_reciter": "Maher Al-Muaiqly",
                    "ayah_references": ["97:1", "97:2"],
                },
                {
                    "selected_reciter": "Yasser Al-Dosari",
                    "ayah_references": ["107:1"],
                },
            ],
        }

    def test_reciter_aliases_are_normalized(self):
        self.assertEqual(canonical_reciter("Yasser Al-Dosari"), "yasser")
        self.assertEqual(canonical_reciter("Maher Al-Muaiqly"), "maher")

    def test_yasser_replay_can_reuse_maher_ayahs_only_with_explicit_flag(self):
        self.assertFalse(may_replay_for_reciter(
            self.history, ["97:1"], "Yasser Al-Dosari"
        ))
        self.assertTrue(may_replay_for_reciter(
            self.history, ["97:1"], "Yasser Al-Dosari",
            allow_other_reciter_replay=True,
        ))

    def test_yasser_cannot_replay_his_own_prior_ayah(self):
        self.assertFalse(may_replay_for_reciter(
            self.history, ["107:1"], "Yasser Al-Dosari",
            allow_other_reciter_replay=True,
        ))

    def test_maher_duplicate_protection_is_unchanged(self):
        self.assertFalse(may_replay_for_reciter(
            self.history, ["97:1"], "Maher Al-Muaiqly"
        ))
        self.assertFalse(may_replay_for_reciter(
            self.history, ["107:1"], "Maher Al-Muaiqly"
        ))

    def test_unattributed_legacy_aggregate_refs_block_everyone(self):
        history = {
            "schema_version": 1,
            "ayah_references": ["12:4"],
            "deliveries": [],
        }
        self.assertEqual(
            reciter_delivery_references(history, "Yasser Al-Dosari"),
            {"12:4"},
        )
        self.assertFalse(may_replay_for_reciter(
            history, ["12:4"], "Yasser Al-Dosari",
            allow_other_reciter_replay=True,
        ))

    def test_legacy_delivery_without_reciter_defaults_to_maher(self):
        history = {
            "schema_version": 1,
            "ayah_references": ["5:1"],
            "deliveries": [{"ayah_references": ["5:1"]}],
        }
        self.assertEqual(
            reciter_delivery_references(history, "Maher Al-Muaiqly"),
            {"5:1"},
        )
        self.assertEqual(
            reciter_delivery_references(history, "Yasser Al-Dosari"),
            set(),
        )

    def test_cross_reciter_exception_cannot_be_enabled_for_maher(self):
        with self.assertRaisesRegex(ValueError, "restricted to Yasser"):
            may_replay_for_reciter(
                self.history, ["107:1"], "Maher Al-Muaiqly",
                allow_other_reciter_replay=True,
            )


if __name__ == "__main__":
    unittest.main()
