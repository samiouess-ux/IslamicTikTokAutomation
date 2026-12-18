import unittest
from unittest.mock import patch

import numpy as np

from src.arabic_ctc_aligner import ctc_viterbi_word_spans


class ArabicCtcAlignerTests(unittest.TestCase):
    def test_onnx_session_is_reused_for_repeated_alignment_calls(self):
        from src import arabic_ctc_aligner

        class FakeSession:
            pass

        with patch("onnxruntime.InferenceSession", return_value=FakeSession()) as create:
            arabic_ctc_aligner._get_onnx_session.cache_clear()
            first = arabic_ctc_aligner._get_onnx_session("/tmp/model.int8.onnx")
            second = arabic_ctc_aligner._get_onnx_session("/tmp/model.int8.onnx")
            self.assertIs(first, second)
            create.assert_called_once_with(
                "/tmp/model.int8.onnx", providers=["CPUExecutionProvider"]
            )
            arabic_ctc_aligner._get_onnx_session.cache_clear()

    def test_viterbi_maps_two_words_and_separator(self):
        vocab = {"<pad>": 0, "|": 1, "ا": 2, "ب": 3}
        # CTC path: blank, ا, blank, |, blank, ب, blank.
        path = [0, 2, 2, 0, 1, 1, 0, 3, 3, 0]
        logits = np.full((len(path), 4), -8.0, dtype=np.float64)
        for frame, token in enumerate(path):
            logits[frame, token] = 0.0
        logits -= np.log(np.exp(logits).sum(axis=1, keepdims=True))
        events = ctc_viterbi_word_spans(logits, ["ا", "ب"], vocab)
        self.assertEqual([event[0] for event in events], [1, 2])
        self.assertAlmostEqual(events[0][1], 20.0)
        self.assertAlmostEqual(events[0][2], 60.0)
        self.assertAlmostEqual(events[1][1], 140.0)
        self.assertAlmostEqual(events[1][2], 180.0)
        self.assertGreater(events[0][3], 0.99)
        self.assertGreater(events[1][3], 0.99)

    def test_repeated_character_requires_blank_transition(self):
        vocab = {"<pad>": 0, "|": 1, "ا": 2}
        path = [0, 2, 2, 0, 2, 2, 0]
        logits = np.full((len(path), 3), -8.0, dtype=np.float64)
        for frame, token in enumerate(path):
            logits[frame, token] = 0.0
        logits -= np.log(np.exp(logits).sum(axis=1, keepdims=True))
        events = ctc_viterbi_word_spans(logits, ["اا"], vocab)
        self.assertEqual(len(events), 1)
        self.assertAlmostEqual(events[0][1], 20.0)
        self.assertAlmostEqual(events[0][2], 120.0)

    def test_quranic_small_waw_and_alif_wasla_are_normalized_for_model_only(self):
        from src.arabic_ctc_aligner import _clean_words

        # Uthmani characters are represented by ordinary acoustic-model tokens.
        # The caller's canonical display string is not modified by this helper.
        vocab = {"ا": 1, "و": 2, "|": 3}
        self.assertEqual(_clean_words("ٱۥ", vocab), ["او"])

    def test_quranic_small_yeh_is_normalized_for_model_only(self):
        from src.arabic_ctc_aligner import _clean_words

        vocab = {"ب": 1, "ي": 2, "م": 3, "ث": 4, "ل": 5, "ه": 6, "|": 7}
        self.assertEqual(_clean_words("بِمِثۡلِهِۦ", vocab), ["بمثلهي"])

    def test_silent_alif_al_fariqa_is_omitted_for_acoustic_alignment(self):
        from src.arabic_ctc_aligner import _clean_words

        vocab = {"ي": 1, "ر": 2, "ج": 3, "و": 4, "|": 5}
        self.assertEqual(_clean_words("يَرۡجُواْ", vocab), ["يرجو"])

    def test_tashkeel_is_removed_even_when_present_in_model_vocabulary(self):
        from src.arabic_ctc_aligner import _clean_words

        # A model vocabulary may contain vowel marks; they must not be
        # treated as acoustic letters or prevent silent alif normalization.
        vocab = {
            "ي": 1, "ر": 2, "ج": 3, "و": 4, "ا": 5,
            "َ": 6, "ْ": 7, "|": 8,
        }
        self.assertEqual(_clean_words("يَرْجُواْ", vocab), ["يرجو"])

    def test_unknown_character_fails_closed(self):
        from src.arabic_ctc_aligner import _clean_words
        with self.assertRaises(ValueError):
            _clean_words("ز", {"ا": 1, "|": 2})


if __name__ == "__main__":
    unittest.main()
