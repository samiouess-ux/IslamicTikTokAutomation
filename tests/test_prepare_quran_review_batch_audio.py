import io
import json
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import prepare_quran_review_batch_audio as module


class FakeArchive:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def namelist(self):
        counts = [7,286,200,176,120,165,206,75,129,109,123,111,43,52,99,128,111,110,98,135,112,78,118,64,77,227,93,88,69,60,34,30,73,54,45,83,182,88,75,85,54,53,89,59,37,35,38,29,18,45,60,49,62,55,78,96,29,22,24,13,14,11,11,18,12,12,30,52,52,44,28,28,20,56,40,31,50,40,46,42,29,19,36,25,22,17,19,26,30,20,15,21,11,8,8,19,5,8,8,11,11,8,3,9,5,4,7,3,6,3,5,4,5,6]
        return [f"actual/10-{s:03d}{a:03d}-A08.mp3" for s, count in enumerate(counts, 1) for a in range(1, count + 1)]

    def open(self, member):
        return io.BytesIO(b"fake-mp3")


class QuranBatchAudioTests(unittest.TestCase):
    def test_ctc_only_normalization_removes_rub_el_hizb_marker_without_changing_words(self):
        entries = [
            ((18, 15), "وَتَحْسَبُهُمْ"),
            ((18, 16), "۞"),
            ((18, 16), "مِنْهَا"),
            ((18, 16), "مَرْفَقًا۞"),
        ]
        self.assertEqual(
            module._ctc_alignment_entries(entries),
            [
                ((18, 15), "وَتَحْسَبُهُمْ"),
                ((18, 16), "مِنْهَا"),
                ((18, 16), "مَرْفَقًا"),
            ],
        )

    def test_yasser_pcm_master_boundaries_are_sample_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sources = [root / "ayah1.mp3", root / "ayah2.mp3"]
            for source in sources:
                source.write_bytes(b"mock-mp3")
            def fake_decode(command, **kwargs):
                destination = Path(command[-1])
                destination.parent.mkdir(parents=True, exist_ok=True)
                frames = 44100 if "001" in destination.name else 22050
                with wave.open(str(destination), "wb") as output:
                    output.setnchannels(1)
                    output.setsampwidth(2)
                    output.setframerate(44100)
                    output.writeframes(b"\x00\x00" * frames)
                return None
            with patch.object(module.subprocess, "run", side_effect=fake_decode):
                boundaries, duration = module.build_sample_exact_yasser_audio(
                    sources, root / "passage.wav"
                )
            self.assertEqual(boundaries, [1.0])
            self.assertEqual(duration, 1.5)
            with wave.open(str(root / "passage.wav"), "rb") as master:
                self.assertEqual(master.getnframes(), 66150)

    def test_ctc_consensus_accepts_stable_boundaries_even_with_low_diagnostic_scores(self):
        primary = [[1, 100.0, 300.0, 0.36], [2, 400.0, 650.0, 0.42]]
        secondary = [[1, 110.0, 310.0, 0.39], [2, 410.0, 660.0, 0.41]]
        module.validate_ctc_alignment_consensus(primary, 1.0, secondary, 0.99)

    def test_ctc_consensus_ignores_drift_outside_target_ayah(self):
        primary = [[1, 100.0, 300.0, 0.95], [2, 400.0, 650.0, 0.95], [3, 700.0, 900.0, 0.95]]
        secondary = [[1, 500.0, 700.0, 0.95], [2, 710.0, 960.0, 0.95], [3, 1300.0, 1500.0, 0.95]]
        module.validate_ctc_alignment_consensus(
            primary, 0.0, secondary, 0.0,
            target_word_indices={2},
        )

    def test_ctc_consensus_still_rejects_target_ayah_drift(self):
        primary = [[1, 100.0, 300.0, 0.95], [2, 400.0, 650.0, 0.95]]
        secondary = [[1, 110.0, 310.0, 0.95], [2, 900.0, 1150.0, 0.95]]
        with self.assertRaisesRegex(RuntimeError, "target boundaries are unstable"):
            module.validate_ctc_alignment_consensus(
                primary, 0.0, secondary, 0.0,
                target_word_indices={2},
            )

    def test_ctc_consensus_allows_internal_word_tail_drift_but_checks_ayah_edges(self):
        primary = [
            [1, 100.0, 300.0, 0.95],
            [2, 400.0, 650.0, 0.95],
            [3, 1600.0, 1800.0, 0.95],
        ]
        secondary = [
            [1, 110.0, 310.0, 0.95],
            [2, 410.0, 1510.0, 0.95],
            [3, 1610.0, 1810.0, 0.95],
        ]
        module.validate_ctc_alignment_consensus(
            primary, 0.0, secondary, 0.0,
            target_word_indices={1},
            target_end_word_indices={3},
        )

    def test_ctc_consensus_allows_internal_start_drift_but_checks_ayah_edges(self):
        primary = [
            [1, 100.0, 300.0, 0.95],
            [2, 400.0, 650.0, 0.95],
            [3, 1600.0, 1800.0, 0.95],
        ]
        secondary = [
            [1, 110.0, 310.0, 0.95],
            [2, 1100.0, 1350.0, 0.95],
            [3, 1610.0, 1810.0, 0.95],
        ]
        module.validate_ctc_alignment_consensus(
            primary, 0.0, secondary, 0.0,
            target_word_indices={1},
            target_end_word_indices={3},
        )

    def test_ctc_consensus_still_rejects_unstable_final_ayah_edge(self):
        primary = [[1, 100.0, 300.0, 0.95], [2, 400.0, 650.0, 0.95]]
        secondary = [[1, 110.0, 310.0, 0.95], [2, 410.0, 1510.0, 0.95]]
        with self.assertRaisesRegex(RuntimeError, "target boundaries are unstable"):
            module.validate_ctc_alignment_consensus(
                primary, 0.0, secondary, 0.0,
                target_word_indices={1, 2},
                target_end_word_indices={2},
            )

    def test_ctc_triplet_uses_two_agreeing_contexts_and_midpoint_edges(self):
        first = [[1, 100.0, 300.0, 0.95], [2, 400.0, 650.0, 0.95]]
        agreeing = [[1, 110.0, 310.0, 0.95], [2, 410.0, 660.0, 0.95]]
        outlier = [[1, 900.0, 1100.0, 0.99], [2, 1200.0, 1450.0, 0.99]]
        events, offset, start, end = module.select_ctc_triplet_consensus(
            [(first, 0.0), (agreeing, 0.0), (outlier, 0.0)],
            tolerance_seconds=0.35,
            target_word_indices={1},
            target_end_word_indices={2},
        )
        self.assertIs(events, first)
        self.assertEqual(offset, 0.0)
        self.assertAlmostEqual(start, 0.105)
        self.assertAlmostEqual(end, 0.655)

    def test_ctc_triplet_rejects_when_no_pair_agrees(self):
        alignments = [
            ([[1, 100.0, 300.0, 0.95], [2, 400.0, 650.0, 0.95]], 0.0),
            ([[1, 700.0, 900.0, 0.95], [2, 1000.0, 1250.0, 0.95]], 0.0),
            ([[1, 1400.0, 1600.0, 0.95], [2, 1700.0, 1950.0, 0.95]], 0.0),
        ]
        with self.assertRaisesRegex(RuntimeError, "No two complete CTC contexts agree"):
            module.select_ctc_triplet_consensus(
                alignments, target_word_indices={1}, target_end_word_indices={2}
            )

    def test_ctc_triplet_rejects_start_agreement_without_end_agreement(self):
        alignments = [
            ([[1, 100.0, 300.0, 0.95], [2, 400.0, 650.0, 0.95]], 0.0),
            ([[1, 110.0, 310.0, 0.95], [2, 1200.0, 1450.0, 0.95]], 0.0),
            ([[1, 120.0, 320.0, 0.95], [2, 2000.0, 2250.0, 0.95]], 0.0),
        ]
        with self.assertRaisesRegex(RuntimeError, "No two complete CTC contexts agree"):
            module.select_ctc_triplet_consensus(
                alignments, target_word_indices={1}, target_end_word_indices={2}
            )

    def test_ctc_consensus_rejects_unstable_word_boundaries(self):
        primary = [[1, 100.0, 300.0, 0.95], [2, 400.0, 650.0, 0.95]]
        secondary = [[1, 700.0, 900.0, 0.95], [2, 1000.0, 1250.0, 0.95]]
        with self.assertRaisesRegex(RuntimeError, "boundaries are unstable"):
            module.validate_ctc_alignment_consensus(primary, 0.0, secondary, 0.0)

    def test_ctc_consensus_rejects_missing_word_alignment(self):
        primary = [[1, 100.0, 300.0, 0.95], [2, 400.0, 650.0, 0.95]]
        with self.assertRaisesRegex(RuntimeError, "same complete word sequence"):
            module.validate_ctc_alignment_consensus(primary, 0.0, primary[:1], 0.0)

    def test_yasser_audio_preserves_original_transition_between_ayahs(self):
        class JsonResponse:
            def __init__(self, payload):
                self.payload = payload
                self.status_code = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def raise_for_status(self):
                return None
            def json(self):
                return self.payload

        class AudioResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def raise_for_status(self):
                return None
            def iter_content(self, chunk_size):
                yield b"x" * 2048

        class FakeSession:
            def __init__(self):
                self.headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def request(self, method, url, **kwargs):
                if url.endswith("/oauth2/token"):
                    return JsonResponse({"access_token": "test-token"})
                if url.endswith("/resources/chapter_reciters"):
                    return JsonResponse({"reciters": [{
                        "id": 77, "name": "Yasser Al-Dosari",
                        "style": {"name": "Murattal"}, "qirat": {"name": "Hafs"},
                    }]})
                if "/chapter_recitations/" in url:
                    return JsonResponse({"audio_file": {
                        "audio_url": "https://audio.example/chapter.mp3",
                        "timestamps": [
                            {"verse_key": "12:1", "timestamp_from": 0, "timestamp_to": 4500},
                            {"verse_key": "12:2", "timestamp_from": 5000, "timestamp_to": 10000},
                        ],
                    }})
                raise AssertionError(url)
            def get(self, url, **kwargs):
                self.audio_url = url
                return AudioResponse()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ffmpeg_commands = []
            def fake_ffmpeg(command, **kwargs):
                ffmpeg_commands.append(list(command))
                Path(command[-1]).write_bytes(b"extracted-ayah-audio")
                return None
            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module.requests, "Session", return_value=FakeSession()),
                patch.object(module.subprocess, "run", side_effect=fake_ffmpeg),
                patch.object(module, "probe", side_effect=[10.0, 5.0, 5.0]),
                patch.object(module, "resolve_yasser_ayah_ctc_boundaries", side_effect=[(0.0, 5.0), (5.0, 10.0)]),
            ):
                durations, processed, files, alignment_files, alignment_offsets = module.prepare_yasser_verse_files(
                    12, [1, 2], root / "candidate",
                )
            self.assertEqual(set(files), {"1", "2"})
            self.assertEqual(durations, {1: 5.0, 2: 5.0})
            self.assertEqual(processed, {"1": 5.0, "2": 5.0})
            self.assertTrue(Path(files["1"]).is_file())
            self.assertTrue(Path(files["2"]).is_file())
            self.assertEqual(set(alignment_files), {"1", "2"})
            self.assertEqual(alignment_offsets["2"], 4.88)
            self.assertIn("atrim=start=0.000:end=4.880,asetpts=PTS-STARTPTS", ffmpeg_commands[0])
            self.assertIn("atrim=start=4.880:end=10.000,asetpts=PTS-STARTPTS", ffmpeg_commands[1])
            self.assertEqual(alignment_files["1"], alignment_files["2"])
            self.assertTrue(Path(alignment_files["2"]).is_file())
            self.assertTrue((root / "candidate" / "temporary_yasser_chapter.mp3").exists())


    def test_yasser_accepts_context_verified_ctc_onset_before_late_provider_hint(self):
        class JsonResponse:
            def __init__(self, payload):
                self.payload = payload
                self.status_code = 200
            def raise_for_status(self):
                return None
            def json(self):
                return self.payload

        class AudioResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def raise_for_status(self):
                return None
            def iter_content(self, chunk_size):
                yield b"x" * 2048

        class FakeSession:
            def __init__(self):
                self.headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def request(self, method, url, **kwargs):
                if url.endswith("/oauth2/token"):
                    return JsonResponse({"access_token": "test-token"})
                if url.endswith("/resources/chapter_reciters"):
                    return JsonResponse({"reciters": [{
                        "id": 77, "name": "Yasser Al-Dosari",
                        "style": {"name": "Murattal"}, "qirat": {"name": "Hafs"},
                    }]})
                if "/chapter_recitations/" in url:
                    return JsonResponse({"audio_file": {
                        "audio_url": "https://audio.example/chapter.mp3",
                        "timestamps": [{
                            "verse_key": "18:6",
                            "timestamp_from": 56140,
                            "timestamp_to": 67210,
                        }],
                    }})
                raise AssertionError(url)
            def get(self, url, **kwargs):
                return AudioResponse()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def fake_ffmpeg(command, **kwargs):
                Path(command[-1]).write_bytes(b"complete-ayah-audio")
                return None
            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module.requests, "Session", return_value=FakeSession()),
                patch.object(module.subprocess, "run", side_effect=fake_ffmpeg),
                patch.object(module, "probe", side_effect=[90.0, 10.78]),
                patch.object(
                    module, "resolve_yasser_ayah_ctc_boundaries",
                    return_value=(49.280, 59.690),
                ) as resolve_ctc,
            ):
                durations, processed, files, alignment_files, alignment_offsets = (
                    module.prepare_yasser_verse_files(18, [6], root / "candidate")
                )

            resolve_ctc.assert_called_once_with(
                root / "candidate" / "temporary_yasser_chapter.mp3",
                18, 6, 56.140, 67.210,
            )
            self.assertEqual(set(files), {"6"})
            self.assertEqual(set(durations), {6})
            self.assertEqual(alignment_offsets["6"], 49.16)
            self.assertTrue(Path(files["6"]).is_file())


    def test_yasser_rejects_overlapping_provider_intervals(self):
        class JsonResponse:
            def __init__(self, payload):
                self.payload = payload
                self.status_code = 200
            def raise_for_status(self):
                return None
            def json(self):
                return self.payload

        class AudioResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def raise_for_status(self):
                return None
            def iter_content(self, chunk_size):
                yield b"x" * 2048

        class FakeSession:
            def __init__(self):
                self.headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def request(self, method, url, **kwargs):
                if url.endswith("/oauth2/token"):
                    return JsonResponse({"access_token": "test-token"})
                if url.endswith("/resources/chapter_reciters"):
                    return JsonResponse({"reciters": [{
                        "id": 77, "name": "Yasser Al-Dosari",
                        "style": {"name": "Murattal"}, "qirat": {"name": "Hafs"},
                    }]})
                if "/chapter_recitations/" in url:
                    return JsonResponse({"audio_file": {
                        "audio_url": "https://audio.example/chapter.mp3",
                        "timestamps": [
                            {"verse_key": "73:1", "timestamp_from": 3000, "timestamp_to": 8640},
                            {"verse_key": "73:2", "timestamp_from": 8600, "timestamp_to": 11870},
                        ],
                    }})
                raise AssertionError(url)
            def get(self, url, **kwargs):
                return AudioResponse()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def fake_ffmpeg(command, **kwargs):
                Path(command[-1]).write_bytes(b"complete-ayah-audio")
                return None
            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module.requests, "Session", return_value=FakeSession()),
                patch.object(module.subprocess, "run", side_effect=fake_ffmpeg),
                patch.object(module, "probe", side_effect=[15.0, 9.9]),
                patch.object(
                    module, "resolve_yasser_ayah_ctc_boundaries",
                    side_effect=[(0.22, 10.12), (6.26, 8.72)],
                ),
            ):
                with self.assertRaisesRegex(
                    module.YasserTimestampValidationError, "Invalid or out-of-order Yasser timestamps"
                ):
                    module.prepare_yasser_verse_files(73, [1, 2], root / "candidate")

    def test_out_of_budget_final_ayah_does_not_block_valid_contiguous_prefix(self):
        class JsonResponse:
            def __init__(self, payload):
                self.payload = payload
                self.status_code = 200
            def raise_for_status(self):
                return None
            def json(self):
                return self.payload

        class AudioResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def raise_for_status(self):
                return None
            def iter_content(self, chunk_size):
                yield b"x" * 2048

        class FakeSession:
            def __init__(self):
                self.headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def request(self, method, url, **kwargs):
                if url.endswith("/oauth2/token"):
                    return JsonResponse({"access_token": "test-token"})
                if url.endswith("/resources/chapter_reciters"):
                    return JsonResponse({"reciters": [{
                        "id": 77, "name": "Yasser Al-Dosari",
                        "style": {"name": "Murattal"}, "qirat": {"name": "Hafs"},
                    }]})
                if "/chapter_recitations/" in url:
                    return JsonResponse({"audio_file": {
                        "audio_url": "https://audio.example/chapter.mp3",
                        "timestamps": [
                            {"verse_key": "12:1", "timestamp_from": 0, "timestamp_to": 3000},
                            {"verse_key": "12:2", "timestamp_from": 3000, "timestamp_to": 6000},
                            {"verse_key": "12:3", "timestamp_from": 6000, "timestamp_to": 13000},
                        ],
                    }})
                raise AssertionError(url)
            def get(self, url, **kwargs):
                return AudioResponse()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def fake_ffmpeg(command, **kwargs):
                Path(command[-1]).write_bytes(b"complete-ayah-audio")
                return None
            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module.requests, "Session", return_value=FakeSession()),
                patch.object(module.subprocess, "run", side_effect=fake_ffmpeg),
                patch.object(module, "probe", side_effect=[10.0, 3.0, 3.0]),
                patch.object(module, "resolve_yasser_ayah_ctc_boundaries", side_effect=[(0.0, 3.0), (3.0, 6.0), (6.0, 9.5)]) as resolve_ctc,
            ):
                durations, processed, files, alignment_files, alignment_offsets = (
                    module.prepare_yasser_verse_files(
                        12, [1, 2, 3], root / "candidate", max_combined_seconds=6.0,
                    )
                )
            self.assertEqual(durations, {1: 3.0, 2: 3.0})
            self.assertEqual(processed, {"1": 3.0, "2": 3.0})
            self.assertEqual(set(files), {"1", "2"})
            self.assertEqual(set(alignment_files), {"1", "2"})
            self.assertEqual(set(alignment_offsets), {"1", "2"})
            self.assertEqual(alignment_offsets["2"], 2.88)
            self.assertEqual(resolve_ctc.call_count, 3)

    def test_yasser_never_falls_back_to_provider_interval_past_chapter_end(self):
        class JsonResponse:
            def __init__(self, payload):
                self.payload = payload
                self.status_code = 200
            def raise_for_status(self):
                return None
            def json(self):
                return self.payload

        class AudioResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def raise_for_status(self):
                return None
            def iter_content(self, chunk_size):
                yield b"x" * 2048

        class FakeSession:
            def __init__(self):
                self.headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def request(self, method, url, **kwargs):
                if url.endswith("/oauth2/token"):
                    return JsonResponse({"access_token": "test-token"})
                if url.endswith("/resources/chapter_reciters"):
                    return JsonResponse({"reciters": [{
                        "id": 77, "name": "Yasser Al-Dosari",
                        "style": {"name": "Murattal"}, "qirat": {"name": "Hafs"},
                    }]})
                if "/chapter_recitations/" in url:
                    return JsonResponse({"audio_file": {
                        "audio_url": "https://audio.example/chapter.mp3",
                        "timestamps": [
                            {"verse_key": "12:1", "timestamp_from": 0, "timestamp_to": 5000},
                            {"verse_key": "12:2", "timestamp_from": 5000, "timestamp_to": 12000},
                        ],
                    }})
                raise AssertionError(url)
            def get(self, url, **kwargs):
                return AudioResponse()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def fake_ffmpeg(command, **kwargs):
                Path(command[-1]).write_bytes(b"complete-ayah-audio")
                return None
            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module.requests, "Session", return_value=FakeSession()),
                patch.object(module.subprocess, "run", side_effect=fake_ffmpeg),
                patch.object(module, "probe", side_effect=[10.0, 5.0]),
                patch.object(
                    module, "resolve_yasser_ayah_ctc_boundaries",
                    side_effect=RuntimeError("simulated CTC failure on ayah 2"),
                ),
            ):
                with self.assertRaisesRegex(
                    module.YasserTimestampValidationError, "CTC could not verify the complete ayah 12:1"
                ):
                    module.prepare_yasser_verse_files(
                        12, [1, 2], root / "candidate",
                    )

    def assert_yasser_ctc_failure_defers_whole_candidate(self, verses):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [{
                    "candidate_id": "yasser-incomplete-timing",
                    "surah_number": 18,
                    "verses": [{"ayah": number} for number in verses],
                }],
            }
            inventory = {"mapped_verse_count": 6236, "verses": {}}
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(
                    module, "prepare_yasser_verse_files",
                    side_effect=module.YasserTimestampValidationError("CTC could not verify a requested ayah"),
                ) as prepare_audio,
                patch.object(module, "build_sample_exact_yasser_audio") as build_audio,
            ):
                report = module.prepare_batch(
                    batch_path, inventory_path, root / "out",
                    target_count=1, reciter="yasser",
                )

            prepare_audio.assert_called_once()
            build_audio.assert_not_called()
            self.assertEqual(report["audio_prepared_count"], 0)
            self.assertEqual(len(report["items"]), 1)
            item = report["items"][0]
            self.assertEqual(item["status"], "deferred_yasser_invalid_provider_timestamps")
            self.assertEqual(item["selected_verses"], [])
            self.assertEqual(item["requested_verses"], verses)
            self.assertEqual(item["remaining_verses"], verses)
            self.assertFalse(item["passage_complete"])
            self.assertFalse(item["telegram_delivery"])
            self.assertFalse(item["auto_publish"])

    def test_yasser_ctc_failure_never_salvages_a_shorter_prefix(self):
        self.assert_yasser_ctc_failure_defers_whole_candidate([20, 21, 22])

    def test_yasser_friday_ctc_failure_never_retries_shorter_prefixes(self):
        self.assert_yasser_ctc_failure_defers_whole_candidate([20, 21, 22, 23])


    def test_invalid_yasser_provider_timestamps_defer_candidate_and_continue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [
                    {"candidate_id": "bad-timestamps", "surah_number": 60, "verses": [{"ayah": 13}, {"ayah": 14}]},
                    {"candidate_id": "valid-next", "surah_number": 61, "verses": [{"ayah": 1}, {"ayah": 2}]},
                ],
            }
            inventory = {"mapped_verse_count": 6236, "verses": {}}
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            good_audio = root / "valid.mp3"
            good_audio.write_bytes(b"complete-audio")
            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"combined")
                return None
            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module, "prepare_yasser_verse_files", side_effect=[
                    module.YasserTimestampValidationError("ayah interval exceeds chapter duration"),
                    ({1: 5.0, 2: 5.0}, {"1": 5.0, "2": 5.0},
                     {"1": str(good_audio), "2": str(good_audio)}, {}, {}),
                ]),
                patch.object(module, "probe", return_value=10.0),
                patch.object(module, "build_sample_exact_yasser_audio", return_value=([5.0], 10.0)),
                patch.object(module, "create_yasser_inter_verse_silence") as make_silence,
                patch.object(module.subprocess, "run", side_effect=fake_run),
            ):
                report = module.prepare_batch(
                    batch_path, inventory_path, root / "out", target_count=1, reciter="yasser"
                )
            self.assertEqual(report["audio_prepared_count"], 1)
            self.assertEqual(report["items"][0]["status"], "deferred_yasser_invalid_provider_timestamps")
            self.assertEqual(report["items"][0]["selected_verses"], [])
            self.assertEqual(report["items"][0]["remaining_verses"], [13, 14])
            self.assertEqual(report["items"][1]["source_candidate_id"], "valid-next")
            self.assertEqual(report["items"][1]["selected_verses"], [1, 2])
            self.assertEqual(report["items"][1]["inter_verse_silence_seconds"], 0.0)
            make_silence.assert_not_called()
            concat_list = Path(report["items"][1]["audio_file"]).parent / "concat.txt"
            concat_entries = concat_list.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(concat_entries), 2)
            self.assertNotIn("yasser_inter_verse_silence.mp3", concat_list.read_text(encoding="utf-8"))
            self.assertFalse(report["items"][0]["telegram_delivery"])

    def test_yasser_silence_matches_source_sample_rate_and_channels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            metadata = {"streams": [{"sample_rate": "44100", "channels": 1, "channel_layout": "mono"}]}
            with (
                patch.object(module.subprocess, "check_output", return_value=json.dumps(metadata)),
                patch.object(module.subprocess, "run") as run,
                patch.object(module, "probe", return_value=0.261),
            ):
                duration = module.create_yasser_inter_verse_silence(
                    root / "ayah.mp3", root / "silence.mp3", 0.65
                )
            command = run.call_args.args[0]
            self.assertIn("anullsrc=r=44100:cl=mono", command)
            self.assertEqual(duration, 0.261)
            self.assertIn("0.650", command)

    def test_yasser_delivery_requires_at_least_two_complete_ayahs(self):
        self.assertFalse(module.yasser_prefix_is_deliverable({1: 5.0}))
        self.assertFalse(module.yasser_prefix_is_deliverable([]))
        self.assertTrue(module.yasser_prefix_is_deliverable({1: 5.0, 2: 6.0}))
        self.assertTrue(module.yasser_prefix_is_deliverable([1, 2, 3]))

    def test_auto_reciter_alternates_from_last_confirmed_delivery_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            history = Path(tmp) / "history.json"
            self.assertEqual(module.select_auto_reciter(history), "maher")
            history.write_text(json.dumps({
                "schema_version": 1, "ayah_references": [],
                "deliveries": [{"selected_reciter": "Maher Al-Muaiqly"}],
            }), encoding="utf-8")
            self.assertEqual(module.select_auto_reciter(history), "yasser")
            history.write_text(json.dumps({
                "schema_version": 1, "ayah_references": [],
                "deliveries": [{"selected_reciter": "Yasser Al-Dosari"}],
            }), encoding="utf-8")
            self.assertEqual(module.select_auto_reciter(history), "maher")

    def test_downloads_and_verifies_archive_when_server_rejects_range_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_zip = root / "source.zip"
            with ZipFile(source_zip, "w") as archive:
                archive.writestr("audio/001.mp3", b"official-audio")
            def fake_download(url, destination):
                module.shutil.copyfile(source_zip, destination)
                return str(destination), None

            with patch.object(module, "RemoteZip", side_effect=module.remotezip.RangeNotSupported), \
                 patch.object(module.urllib.request, "urlretrieve", side_effect=fake_download):
                with module.open_audio_archive({"source_url": "https://example.invalid/audio.zip"}) as archive:
                    self.assertEqual(archive.namelist(), ["audio/001.mp3"])
                    self.assertEqual(archive.read("audio/001.mp3"), b"official-audio")

    def test_falls_back_when_range_fails_only_when_reading_a_member(self):
        class LateRangeFailureArchive:
            def namelist(self):
                return ["audio/001.mp3"]
            def open(self, member):
                raise module.remotezip.RangeNotSupported("range rejected during member read")
            def close(self):
                pass

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_zip = root / "source.zip"
            with ZipFile(source_zip, "w") as archive:
                archive.writestr("audio/001.mp3", b"official-audio-1")
                archive.writestr("audio/002.mp3", b"official-audio-2")
            def fake_download(url, destination):
                module.shutil.copyfile(source_zip, destination)
                return str(destination), None

            with patch.object(module, "RemoteZip", return_value=LateRangeFailureArchive()), \
                 patch.object(module.urllib.request, "urlretrieve", side_effect=fake_download):
                with module.open_audio_archive({"source_url": "https://example.invalid/audio.zip"}) as archive:
                    with archive.open("audio/001.mp3") as source:
                        self.assertEqual(source.read(), b"official-audio-1")
                    # RemoteZip is closed after fallback; subsequent members
                    # must continue to come from the verified local archive.
                    with archive.open("audio/002.mp3") as source:
                        self.assertEqual(source.read(), b"official-audio-2")

    def test_rejects_corrupt_fallback_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            corrupt_zip = Path(tmp) / "corrupt.zip"
            corrupt_zip.write_bytes(b"not-a-zip")
            with patch.object(module, "RemoteZip", side_effect=module.remotezip.RangeNotSupported), \
                 patch.object(module.urllib.request, "urlretrieve", side_effect=lambda url, path: module.shutil.copyfile(corrupt_zip, path)):
                with self.assertRaisesRegex(ValueError, "archive is invalid"):
                    with module.open_audio_archive({"source_url": "https://example.invalid/audio.zip"}):
                        self.fail("A corrupt archive must never be yielded")

    def test_resolves_manifest_member_with_mojibake_directory_by_unique_basename(self):
        actual = "ayat-12-1-2020/045 Al-Jathiyah العربية/10-045001-A08.mp3"
        requested = "ayat-12-1-2020/045 Al-Jathiyah \ufffd\ufffd/10-045001-A08.mp3"
        self.assertEqual(module.resolve_archive_member([actual], requested), actual)

    def test_rejects_ambiguous_duplicate_audio_basenames(self):
        names = ["one/10-045001-A08.mp3", "two/10-045001-A08.mp3"]
        with self.assertRaisesRegex(ValueError, "found 2"):
            module.resolve_archive_member(names, "broken/path/10-045001-A08.mp3")

    def test_prepares_distinct_surahs_without_approving_or_publishing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [
                    {"candidate_id": "s1", "surah_number": 1, "verses": [{"ayah": 1}, {"ayah": 2}]},
                    {"candidate_id": "s2", "surah_number": 2, "verses": [{"ayah": 1}, {"ayah": 2}]},
                    {"candidate_id": "s3", "surah_number": 3, "verses": [{"ayah": 1}, {"ayah": 2}, {"ayah": 3}]},
                ],
            }
            inventory = {
                "mapped_verse_count": 6236,
                "verses": {f"{s}:{a}": f"manifest/10-{s:03d}{a:03d}-A08.mp3" for s in (1, 2, 3) for a in (1, 2, 3)},
            }
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")

            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"combined")
                return None

            def fake_trim(source, destination, source_duration):
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(b"trimmed")
                return source_duration

            with patch.object(module, "RemoteZip", return_value=FakeArchive()), \
                 patch.object(module, "probe", side_effect=lambda p: ({"s1": 33.0, "s2": 39.0, "s3": 40.0}[Path(p).parents[1].name] if Path(p).name == "passage.mp3" else {"001_001.mp3": 16.0, "001_002.mp3": 17.0, "002_001.mp3": 26.0, "002_002.mp3": 13.0, "003_001.mp3": 20.0, "003_002.mp3": 20.0, "003_003.mp3": 40.0}[Path(p).name])), \
                 patch.object(module, "trim_edge_silence", side_effect=fake_trim), \
                 patch.object(module.subprocess, "run", side_effect=fake_run):
                report = module.prepare_batch(batch_path, inventory_path, root / "out")

            self.assertEqual(report["audio_prepared_count"], 3)
            self.assertEqual(report["preview_part_count"], 3)
            partials = [item for item in report["items"] if item["source_candidate_id"] == "s3"]
            self.assertEqual([item["selected_verses"] for item in partials], [[1, 2]])
            self.assertEqual(partials[0]["requested_verses"], [1, 2, 3])
            self.assertEqual(partials[0]["remaining_verses"], [3])
            self.assertFalse(partials[0]["passage_complete"])
            self.assertEqual(partials[0]["part_count"], 1)
            self.assertEqual(partials[0]["duration_seconds"], 40.0)
            self.assertEqual(partials[0]["processed_verse_durations_seconds"], {1: 20.0, 2: 20.0})
            self.assertIn("only confirmed delivery advances the sequence", report["continuation_policy"])
            self.assertTrue((root / "out" / "s3" / "processed" / "003_003.mp3").is_file())
            self.assertTrue(Path(partials[0]["processed_audio_files"]["1"]).is_file())
            self.assertEqual(report["distinct_surah_count"], 3)
            self.assertFalse(report["rendering_allowed"])
            self.assertFalse(report["telegram_delivery"])
            self.assertFalse(report["auto_publish"])
            self.assertTrue(all(not item.get("audio_approved", True) for item in report["items"]))

    def test_keeps_adding_complete_contiguous_ayahs_after_45_until_60_seconds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [{
                    "candidate_id": "variable-length",
                    "surah_number": 41,
                    "verses": [{"ayah": 1}, {"ayah": 2}, {"ayah": 3}, {"ayah": 4}],
                }],
            }
            inventory = {
                "mapped_verse_count": 6236,
                "verses": {f"41:{n}": f"manifest/10-{41:03d}{n:03d}-A08.mp3" for n in (1, 2, 3, 4)},
            }
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")

            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"combined")
                return None

            trimmed = iter([18.0, 17.0, 11.0, 10.0])
            def fake_trim(source, destination, source_duration):
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(b"trimmed")
                return next(trimmed)

            with patch.object(module, "RemoteZip", return_value=FakeArchive()), \
                 patch.object(module, "probe", side_effect=[20.0, 18.0, 10.0, 10.0, 56.0]), \
                 patch.object(module, "trim_edge_silence", side_effect=fake_trim), \
                 patch.object(module.subprocess, "run", side_effect=fake_run):
                report = module.prepare_batch(batch_path, inventory_path, root / "out", target_count=1)

            item = report["items"][0]
            self.assertEqual(item["selected_verses"], [1, 2, 3, 4])
            self.assertEqual(item["duration_seconds"], 56.0)
            self.assertEqual(item["processed_verse_durations_seconds"], {1: 18.0, 2: 17.0, 3: 11.0, 4: 10.0})
            self.assertEqual(set(item["processed_audio_files"]), {"1", "2", "3", "4"})

    def test_accepts_short_complete_surah_without_artificial_30_second_minimum(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [{
                    "candidate_id": "short-surah",
                    "surah_number": 112,
                    "verses": [{"ayah": 1}, {"ayah": 2}, {"ayah": 3}, {"ayah": 4}],
                }],
            }
            inventory = {
                "mapped_verse_count": 6236,
                "verses": {f"112:{n}": f"manifest/10-{112:03d}{n:03d}-A08.mp3" for n in (1, 2, 3, 4)},
            }
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")

            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"combined")
                return None

            trimmed = iter([3.0, 3.0, 3.0, 3.0])
            def fake_trim(source, destination, source_duration):
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(b"trimmed")
                return next(trimmed)

            with patch.object(module, "RemoteZip", return_value=FakeArchive()), \
                 patch.object(module, "probe", side_effect=[3.0, 3.0, 3.0, 3.0, 12.0]), \
                 patch.object(module, "trim_edge_silence", side_effect=fake_trim), \
                 patch.object(module.subprocess, "run", side_effect=fake_run):
                report = module.prepare_batch(batch_path, inventory_path, root / "out", target_count=1)

            item = report["items"][0]
            self.assertEqual(item["selected_verses"], [1, 2, 3, 4])
            self.assertEqual(item["duration_seconds"], 12.0)
            self.assertEqual(report["minimum_seconds"], 0.0)
            self.assertEqual(report["maximum_seconds"], 45.0)

    def test_allows_a_single_complete_ayah_between_45_and_60_seconds(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {"batch_status": "review_candidates_only", "rendering_allowed": False,
                     "auto_publish": False, "passages": [{"candidate_id": "long-ayah", "surah_number": 18,
                     "verses": [{"ayah": 17}]}]}
            inventory = {"mapped_verse_count": 6236, "verses": {"18:17": "manifest/10-018017-A08.mp3"}}
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"combined")
                return None
            def fake_trim(source, destination, source_duration):
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(b"trimmed")
                return 46.733
            with (patch.object(module, "RemoteZip", return_value=FakeArchive()),
                  patch.object(module, "probe", side_effect=[47.0, 46.733]),
                  patch.object(module, "trim_edge_silence", side_effect=fake_trim),
                  patch.object(module.subprocess, "run", side_effect=fake_run)):
                report = module.prepare_batch(batch_path, inventory_path, root / "out", target_count=1)
            item = report["items"][0]
            self.assertEqual(item["selected_verses"], [17])
            self.assertEqual(item["duration_seconds"], 46.733)
            self.assertEqual(item["status"], "audio_prepared_requires_exact_recording_listen_and_user_review")
            self.assertEqual(item["remaining_verses"], [])
            self.assertEqual(report["maximum_seconds"], 45.0)
            self.assertEqual(report["maximum_complete_ayah_part_seconds"], 60.0)

    def test_defers_a_single_ayah_that_exceeds_60_seconds_without_truncating(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [{"candidate_id": "long-ayah", "surah_number": 2, "verses": [{"ayah": 1}]}],
            }
            inventory = {"mapped_verse_count": 6236, "verses": {"2:1": "manifest/10-002001-A08.mp3"}}
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")

            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"combined")
                return None

            def fake_trim(source, destination, source_duration):
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(b"trimmed")
                return 66.0

            with (
                patch.object(module, "RemoteZip", return_value=FakeArchive()),
                patch.object(module, "probe", side_effect=[66.0, 66.0]),
                patch.object(module, "trim_edge_silence", side_effect=fake_trim),
                patch.object(module.subprocess, "run", side_effect=fake_run),
            ):
                report = module.prepare_batch(batch_path, inventory_path, root / "out", target_count=1)

            item = report["items"][0]
            self.assertEqual(item["status"], "deferred_single_ayah_exceeds_60_seconds")
            self.assertEqual(item["selected_verses"], [])
            self.assertEqual(item["remaining_verses"], [1])
            self.assertFalse(item["passage_complete"])
            self.assertEqual(report["audio_prepared_count"], 0)
            self.assertEqual(report["maximum_seconds"], 45.0)
            self.assertEqual(report["maximum_complete_ayah_part_seconds"], 60.0)

    def test_trim_edge_silence_keeps_mp3_and_preserves_the_recitation_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source.mp3"
            destination = root / "trimmed.mp3"
            module.subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=0.8",
                "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=1.0",
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=1.0",
                "-filter_complex", "[0:a][1:a][2:a]concat=n=3:v=0:a=1[out]",
                "-map", "[out]", "-c:a", "libmp3lame", "-q:a", "2", str(source)
            ], check=True)
            original_duration = module.probe(source)
            trimmed_duration = module.trim_edge_silence(source, destination, original_duration)
            codec = module.subprocess.check_output([
                "ffprobe", "-v", "error", "-select_streams", "a:0",
                "-show_entries", "stream=codec_name", "-of", "default=nw=1:nk=1",
                str(destination)
            ], text=True).strip()
            self.assertEqual(codec, "mp3")
            self.assertLess(trimmed_duration, original_duration - 1.0)
            self.assertGreater(trimmed_duration, 1.0)
            check = module.subprocess.run([
                "ffmpeg", "-hide_banner", "-i", str(destination),
                "-af", "silencedetect=noise=-50dB:d=0.25", "-f", "null", "-"
            ], capture_output=True, text=True)
            self.assertEqual(check.returncode, 0)
            self.assertNotIn("silence_start: 0", check.stderr)
            self.assertNotIn("silence_end:", check.stderr)

    def test_rejects_non_review_only_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps({"batch_status": "approved", "rendering_allowed": True}))
            inventory_path.write_text(json.dumps({"mapped_verse_count": 6236, "verses": {}}))
            with self.assertRaisesRegex(ValueError, "review-only"):
                module.prepare_batch(batch_path, inventory_path, root / "out")


    def test_defers_next_ayah_when_ctc_raises_value_error_after_verified_prefix(self):
        class JsonResponse:
            def __init__(self, payload):
                self.payload = payload
                self.status_code = 200
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def raise_for_status(self):
                return None
            def json(self):
                return self.payload

        class AudioResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def raise_for_status(self):
                return None
            def iter_content(self, chunk_size):
                yield b"x" * 2048

        class FakeSession:
            def __init__(self):
                self.headers = {}
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def request(self, method, url, **kwargs):
                if url.endswith("/oauth2/token"):
                    return JsonResponse({"access_token": "test-token"})
                if url.endswith("/resources/chapter_reciters"):
                    return JsonResponse({"reciters": [{
                        "id": 77, "name": "Yasser Al-Dosari",
                        "style": {"name": "Murattal"}, "qirat": {"name": "Hafs"},
                    }]})
                if "/chapter_recitations/" in url:
                    return JsonResponse({"audio_file": {
                        "audio_url": "https://audio.example/chapter.mp3",
                        "timestamps": [
                            {"verse_key": "12:1", "timestamp_from": 0, "timestamp_to": 5000},
                            {"verse_key": "12:2", "timestamp_from": 5000, "timestamp_to": 10000},
                        ],
                    }})
                raise AssertionError(url)
            def get(self, url, **kwargs):
                return AudioResponse()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def fake_ffmpeg(command, **kwargs):
                Path(command[-1]).write_bytes(b"extracted-ayah-audio")
                return None

            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module.requests, "Session", return_value=FakeSession()),
                patch.object(module.subprocess, "run", side_effect=fake_ffmpeg),
                patch.object(module, "probe", return_value=10.0),
                patch.object(
                    module, "resolve_yasser_ayah_ctc_boundaries",
                    side_effect=[(0.0, 5.0), ValueError("unsupported CTC transcript character")],
                ),
            ):
                with self.assertRaisesRegex(
                    module.YasserTimestampValidationError,
                    "CTC could not verify the complete ayah 12:2",
                ):
                    module.prepare_yasser_verse_files(
                        12, [1, 2], root / "candidate",
                        max_combined_seconds=60.0,
                    )

            self.assertFalse((root / "candidate" / "yasser_ayahs" / "012_002.mp3").exists())



if __name__ == "__main__":
    unittest.main()
