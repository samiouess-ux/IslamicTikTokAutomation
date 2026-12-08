import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from build_yasser_short_surah_replay import (
    REPLAY_MODE,
    YASSER_SHORT_SURAH_REPLAY_ALLOWLIST,
    build_yasser_short_surah_replay_batch,
)


def joined_catalog():
    verses = {}
    for surah, (_, count) in YASSER_SHORT_SURAH_REPLAY_ALLOWLIST.items():
        for ayah in range(1, count + 1):
            verses[f"{surah}:{ayah}"] = {
                "reference": f"{surah}:{ayah}",
                "arabic_uthmani": f"AR-{surah}-{ayah}",
                "english_saheeh_international": f"EN-{surah}-{ayah}",
                "audio_archive_member": f"{surah}/{ayah}.mp3",
            }
    return {
        "status": "complete_join_candidate_requires_human_review_and_recording_approval",
        "rendering_allowed": False,
        "expected_verse_count": len(verses),
        "verses": verses,
    }


def history_for(*, yasser_refs=(), maher_refs=(), unknown_refs=()):
    deliveries = []
    if maher_refs:
        deliveries.append({"selected_reciter": "Maher Al-Muaiqly", "ayah_references": list(maher_refs)})
    if yasser_refs:
        deliveries.append({"selected_reciter": "Yasser Al-Dosari", "ayah_references": list(yasser_refs)})
    all_refs = list(maher_refs) + list(yasser_refs) + list(unknown_refs)
    return {"schema_version": 1, "ayah_references": all_refs, "deliveries": deliveries}


class YasserShortSurahReplayBatchTests(unittest.TestCase):
    def test_allowlist_is_exactly_thirteen_with_correct_final_surah_names(self):
        self.assertEqual(len(YASSER_SHORT_SURAH_REPLAY_ALLOWLIST), 13)
        self.assertEqual(YASSER_SHORT_SURAH_REPLAY_ALLOWLIST[109], ("Al-Kafirun", 6))
        self.assertEqual(YASSER_SHORT_SURAH_REPLAY_ALLOWLIST[110], ("An-Nasr", 3))
        self.assertEqual(YASSER_SHORT_SURAH_REPLAY_ALLOWLIST[111], ("Al-Masad", 5))
        self.assertEqual(YASSER_SHORT_SURAH_REPLAY_ALLOWLIST[112], ("Al-Ikhlas", 4))
        self.assertEqual(YASSER_SHORT_SURAH_REPLAY_ALLOWLIST[113], ("Al-Falaq", 5))
        self.assertEqual(YASSER_SHORT_SURAH_REPLAY_ALLOWLIST[114], ("An-Nas", 6))

    def test_builds_one_complete_surah_and_keeps_all_review_gates_closed(self):
        result = build_yasser_short_surah_replay_batch(
            joined_catalog(), history_for(maher_refs=[f"97:{n}" for n in range(1, 6)])
        )
        self.assertEqual(result["batch_mode"], REPLAY_MODE)
        self.assertFalse(result["rendering_allowed"])
        self.assertFalse(result["telegram_delivery"])
        self.assertFalse(result["auto_publish"])
        item = result["passages"][0]
        self.assertEqual(item["surah_number"], 97)
        self.assertEqual(item["verse_numbers"], [1, 2, 3, 4, 5])
        self.assertEqual([v["reference"] for v in item["verses"]],
                         [f"97:{n}" for n in range(1, 6)])
        self.assertFalse(item["approval"]["ready_to_render"])

    def test_rotation_moves_to_next_surah_after_yasser_confirms_full_replay(self):
        result = build_yasser_short_surah_replay_batch(
            joined_catalog(), history_for(yasser_refs=[f"97:{n}" for n in range(1, 6)])
        )
        self.assertEqual(result["passages"][0]["surah_number"], 99)

    def test_maher_deliveries_do_not_block_yasser_replay(self):
        refs = [f"99:{n}" for n in range(1, 9)]
        result = build_yasser_short_surah_replay_batch(
            joined_catalog(), history_for(maher_refs=refs)
        )
        self.assertEqual(result["passages"][0]["surah_number"], 97)
        result = build_yasser_short_surah_replay_batch(
            joined_catalog(), history_for(maher_refs=refs), count=13
        )
        self.assertIn(99, [item["surah_number"] for item in result["passages"]])

    def test_yasser_prior_delivery_blocks_replay_of_that_surah(self):
        refs = [f"97:{n}" for n in range(1, 6)]
        result = build_yasser_short_surah_replay_batch(
            joined_catalog(), history_for(yasser_refs=refs)
        )
        self.assertNotEqual(result["passages"][0]["surah_number"], 97)
        self.assertEqual(result["blocked_surahs"]["97"],
                         "already_delivered_by_yasser_or_unknown_history")

    def test_unknown_aggregate_reference_blocks_relevant_surah(self):
        result = build_yasser_short_surah_replay_batch(
            joined_catalog(), history_for(unknown_refs=["97:1"])
        )
        self.assertEqual(result["blocked_surahs"]["97"],
                         "already_delivered_by_yasser_or_unknown_history")
        self.assertNotEqual(result["passages"][0]["surah_number"], 97)

    def test_deferred_ayah_blocks_entire_surah_not_partial_suffix(self):
        result = build_yasser_short_surah_replay_batch(
            joined_catalog(), history_for(), deferred_ayah_references=["99:8"]
        )
        self.assertEqual(result["blocked_surahs"]["99"], "contains_deferred_ayah")
        self.assertNotIn(99, [item["surah_number"] for item in result["passages"]])

    def test_missing_or_incomplete_catalog_ayah_fails_closed(self):
        joined = joined_catalog()
        del joined["verses"]["97:5"]
        joined["expected_verse_count"] -= 1
        with self.assertRaisesRegex(ValueError, "exactly ayahs 1-5"):
            build_yasser_short_surah_replay_batch(joined, history_for())

    def test_excluded_surah_107_is_not_in_allowlist(self):
        self.assertNotIn(107, YASSER_SHORT_SURAH_REPLAY_ALLOWLIST)


if __name__ == "__main__":
    unittest.main()
