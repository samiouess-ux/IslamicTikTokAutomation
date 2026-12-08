import io
import json
import sys
import tempfile
import unittest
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
    def test_yasser_audio_is_extracted_as_individual_timestamped_ayah_files(self):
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
                            {"verse_key": "12:2", "timestamp_from": 5000, "timestamp_to": 12000},
                        ],
                    }})
                raise AssertionError(url)
            def get(self, url, **kwargs):
                self.audio_url = url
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
            self.assertEqual(alignment_offsets["2"], 5.0)
            self.assertEqual(alignment_files["1"], alignment_files["2"])
            self.assertTrue(Path(alignment_files["2"]).is_file())
            self.assertTrue((root / "candidate" / "temporary_yasser_chapter.mp3").exists())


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
                    side_effect=[(0.0, 5.0), RuntimeError("simulated CTC failure on ayah 2")],
                ),
            ):
                with self.assertRaisesRegex(
                    module.YasserTimestampValidationError, "beyond chapter duration"
                ):
                    module.prepare_yasser_verse_files(
                        12, [1, 2], root / "candidate",
                    )

    def test_invalid_yasser_provider_timestamps_defer_candidate_and_continue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [
                    {"candidate_id": "bad-timestamps", "surah_number": 60, "verses": [{"ayah": 13}, {"ayah": 14}]},
                    {"candidate_id": "valid-next", "surah_number": 68, "verses": [{"ayah": 8}, {"ayah": 9}]},
                ],
            }
            inventory = {"mapped_verse_count": 6236, "verses": {}}
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            manifest_path = root / "semantic-boundaries.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            manifest_path.write_text(json.dumps({
                "schema_version": 1,
                "passages": [
                    {
                        "boundary_id": "surah-60-13-14",
                        "surah_number": 60, "start_ayah": 13, "end_ayah": 14,
                        "status": "approved", "rationale": "Test fixture only.",
                        "sources": ["test-source"], "reviewer": "test-reviewer",
                        "review_date": "2026-12-08",
                    },
                    {
                        "boundary_id": "surah-68-8-9",
                        "surah_number": 68, "start_ayah": 8, "end_ayah": 9,
                        "status": "approved", "rationale": "Test fixture only.",
                        "sources": ["test-source"], "reviewer": "test-reviewer",
                        "review_date": "2026-12-08",
                    },
                ],
            }), encoding="utf-8")
            good_audio = root / "valid.mp3"
            good_audio.write_bytes(b"complete-audio")
            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"combined")
                return None
            def fake_silence(reference, output, duration):
                output.write_bytes(b"silence")
                return 0.25
            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module, "prepare_yasser_verse_files", side_effect=[
                    module.YasserTimestampValidationError("ayah interval exceeds chapter duration"),
                    ({8: 5.0, 9: 5.0}, {"8": 5.0, "9": 5.0},
                     {"8": str(good_audio), "9": str(good_audio)}, {}, {}),
                ]),
                patch.object(module, "probe", return_value=10.0),
                patch.object(module, "create_yasser_inter_verse_silence", side_effect=fake_silence),
                patch.object(module.subprocess, "run", side_effect=fake_run),
            ):
                report = module.prepare_batch(
                    batch_path, inventory_path, root / "out", target_count=1, reciter="yasser",
                    passage_manifest_path=manifest_path,
                )
            self.assertEqual(report["audio_prepared_count"], 1)
            self.assertEqual(report["items"][0]["status"], "deferred_yasser_invalid_provider_timestamps")
            self.assertEqual(report["items"][0]["selected_verses"], [])
            self.assertEqual(report["items"][0]["remaining_verses"], [13, 14])
            self.assertEqual(report["items"][1]["source_candidate_id"], "valid-next")
            self.assertEqual(report["items"][1]["selected_verses"], [8, 9])
            self.assertEqual(report["items"][1]["inter_verse_silence_seconds"], 0.25)
            concat_list = Path(report["items"][1]["audio_file"]).parent / "concat.txt"
            concat_entries = concat_list.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(concat_entries), 3)
            self.assertIn("yasser_inter_verse_silence.mp3", concat_entries[1])
            self.assertFalse(report["items"][0]["telegram_delivery"])


    def test_yasser_short_surah_replay_prepares_entire_allowlisted_surah_without_manifest(self):
        from build_yasser_short_surah_replay import (
            REPLAY_MODE, REPLAY_ALLOWLIST_VERSION,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            refs = [f"97:{n}" for n in range(1, 6)]
            verses = [
                {
                    "ayah": n,
                    "reference": f"97:{n}",
                    "arabic_uthmani": f"AR-{n}",
                    "english_saheeh_international": f"EN-{n}",
                    "official_audio_archive_member": f"97/{n}.mp3",
                }
                for n in range(1, 6)
            ]
            batch = {
                "batch_status": "review_candidates_only",
                "batch_mode": REPLAY_MODE,
                "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [{
                    "candidate_id": "yasser_short_replay_s097_v1",
                    "surah_number": 97,
                    "expected_ayah_count": 5,
                    "replay_mode": REPLAY_MODE,
                    "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                    "selected_reciter": "Yasser Al-Dosari",
                    "verses": verses,
                }],
            }
            batch_path = root / "batch.json"
            inventory_path = root / "inventory.json"
            history_path = root / "history.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps({
                "mapped_verse_count": 6236, "verses": {},
            }), encoding="utf-8")
            history_path.write_text(json.dumps({
                "schema_version": 1,
                "ayah_references": refs,
                "deliveries": [{
                    "selected_reciter": "Maher Al-Muaiqly",
                    "ayah_references": refs,
                }],
            }), encoding="utf-8")
            audio_files = {}
            for number in range(1, 6):
                audio_path = root / f"ayah-{number}.mp3"
                audio_path.write_bytes(b"complete-ayah")
                audio_files[str(number)] = str(audio_path)

            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"complete-surah-audio")
                return None

            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module, "prepare_yasser_verse_files", return_value=(
                    {n: 15.0 for n in range(1, 6)},
                    {str(n): 15.0 for n in range(1, 6)},
                    audio_files, {}, {},
                )),
                patch.object(module, "probe", return_value=82.0),
                patch.object(module, "create_yasser_inter_verse_silence", return_value=0.25),
                patch.object(module.subprocess, "run", side_effect=fake_run),
            ):
                report = module.prepare_batch(
                    batch_path, inventory_path, root / "audio-out",
                    target_count=1, reciter="yasser", history_path=history_path,
                    passage_manifest_path=root / "missing-manifest.json",
                    short_surah_replay=True,
                )
            item = report["items"][0]
            self.assertEqual(report["audio_prepared_count"], 1)
            self.assertEqual(item["selected_verses"], [1, 2, 3, 4, 5])
            self.assertEqual(item["requested_verses"], [1, 2, 3, 4, 5])
            self.assertTrue(item["passage_complete"])
            self.assertEqual(item["remaining_verses"], [])
            self.assertIsNone(item["semantic_boundary_id"])
            self.assertEqual(item["replay_mode"], REPLAY_MODE)
            self.assertEqual(report["replay_mode"], REPLAY_MODE)
            self.assertIsNone(report["hard_maximum_seconds"])
            self.assertFalse(report["telegram_delivery"])
            self.assertFalse(report["auto_publish"])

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
                    root / "ayah.mp3", root / "silence.mp3", 0.25
                )
            command = run.call_args.args[0]
            self.assertIn("anullsrc=r=44100:cl=mono", command)
            self.assertEqual(duration, 0.261)
            self.assertIn("0.250", command)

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

    def test_dedicated_yasser_replay_prepares_the_entire_allowlisted_surah(self):
        from build_yasser_short_surah_replay import (
            REPLAY_MODE, REPLAY_ALLOWLIST_VERSION,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            verses = [
                {"ayah": number, "reference": f"97:{number}",
                 "arabic_uthmani": f"نص {number}",
                 "english_saheeh_international": f"Verse {number}",
                 "official_audio_archive_member": f"97/{number}.mp3"}
                for number in range(1, 6)
            ]
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "telegram_delivery": False,
                "auto_publish": False,
                "batch_mode": REPLAY_MODE,
                "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                "passages": [{
                    "candidate_id": "yasser_short_replay_s097_v1",
                    "surah_number": 97,
                    "expected_ayah_count": 5,
                    "replay_mode": REPLAY_MODE,
                    "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                    "selected_reciter": "Yasser Al-Dosari",
                    "verses": verses,
                }],
            }
            inventory = {"mapped_verse_count": 6236, "verses": {}}
            history = {
                "schema_version": 1,
                "ayah_references": [f"97:{n}" for n in range(1, 6)],
                "deliveries": [{
                    "selected_reciter": "Maher Al-Muaiqly",
                    "ayah_references": [f"97:{n}" for n in range(1, 6)],
                }],
            }
            batch_path, inventory_path, history_path = (
                root / "batch.json", root / "inventory.json", root / "history.json"
            )
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            history_path.write_text(json.dumps(history), encoding="utf-8")

            def fake_prepare(surah, numbers, candidate_dir, **kwargs):
                processed = {}
                for number in numbers:
                    audio = candidate_dir / "processed" / f"{surah:03d}_{number:03d}.mp3"
                    audio.parent.mkdir(parents=True, exist_ok=True)
                    audio.write_bytes(b"whole ayah")
                    processed[str(number)] = str(audio)
                durations = {number: 12.0 for number in numbers}
                return durations, durations, processed, {}, {}

            def fake_silence(reference, output, seconds):
                output.write_bytes(b"silence")
                return seconds

            def fake_run(command, **kwargs):
                Path(command[-1]).write_bytes(b"complete surah audio")

            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module, "prepare_yasser_verse_files", side_effect=fake_prepare),
                patch.object(module, "create_yasser_inter_verse_silence", side_effect=fake_silence),
                patch.object(module.subprocess, "run", side_effect=fake_run),
                patch.object(module, "probe", return_value=82.0),
            ):
                report = module.prepare_batch(
                    batch_path, inventory_path, root / "out", target_count=1,
                    reciter="yasser", history_path=history_path,
                    short_surah_replay=True,
                )

            self.assertEqual(report["audio_prepared_count"], 1)
            item = report["items"][0]
            self.assertEqual(item["selected_verses"], [1, 2, 3, 4, 5])
            self.assertEqual(item["requested_verses"], [1, 2, 3, 4, 5])
            self.assertTrue(item["passage_complete"])
            self.assertEqual(item["replay_mode"], REPLAY_MODE)
            self.assertEqual(item["replay_allowlist_version"], REPLAY_ALLOWLIST_VERSION)
            self.assertEqual(item["duration_seconds"], 82.0)
            self.assertFalse(item["audio_approved"])
            self.assertFalse(report["rendering_allowed"])
            self.assertFalse(report["telegram_delivery"])
            self.assertFalse(report["auto_publish"])

    def test_replay_batch_cannot_bypass_dedicated_mode_flag(self):
        from build_yasser_short_surah_replay import (
            REPLAY_MODE, REPLAY_ALLOWLIST_VERSION,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch_path, inventory_path = root / "batch.json", root / "inventory.json"
            batch_path.write_text(json.dumps({
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "batch_mode": REPLAY_MODE,
                "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                "passages": [],
            }), encoding="utf-8")
            inventory_path.write_text(json.dumps({"mapped_verse_count": 6236, "verses": {}}))
            with self.assertRaisesRegex(ValueError, "dedicated replay mode flag"):
                module.prepare_batch(
                    batch_path, inventory_path, root / "out",
                    reciter="yasser", short_surah_replay=False,
                )

    def test_yasser_without_reviewed_semantic_boundary_is_deferred_before_audio_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = {
                "batch_status": "review_candidates_only",
                "rendering_allowed": False,
                "auto_publish": False,
                "passages": [{
                    "candidate_id": "yasser-candidate",
                    "surah_number": 89,
                    "verses": [{"ayah": 31}, {"ayah": 32}],
                }],
            }
            inventory = {"mapped_verse_count": 6236, "verses": {}}
            batch_path = root / "batch.json"
            inventory_path = root / "inventory.json"
            manifest_path = root / "manifest.json"
            history_path = root / "history.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            inventory_path.write_text(json.dumps(inventory), encoding="utf-8")
            manifest_path.write_text(json.dumps({"schema_version": 1, "passages": []}), encoding="utf-8")
            history_path.write_text(json.dumps({"ayah_references": []}), encoding="utf-8")

            with (
                patch.dict("os.environ", {"QF_CLIENT_ID": "client", "QF_CLIENT_SECRET": "secret"}),
                patch.object(module, "prepare_yasser_verse_files") as prepare_audio,
            ):
                report = module.prepare_batch(
                    batch_path, inventory_path, root / "out",
                    target_count=1, reciter="yasser", history_path=history_path,
                    passage_manifest_path=manifest_path,
                )

            self.assertEqual(report["audio_prepared_count"], 0)
            self.assertEqual(
                report["items"][0]["status"],
                "deferred_yasser_semantic_boundary_pending_review",
            )
            self.assertEqual(report["items"][0]["selected_verses"], [])
            self.assertFalse(report["rendering_allowed"])
            prepare_audio.assert_not_called()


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
                patch.object(module, "probe", side_effect=[10.0, 5.0, 5.0]),
                patch.object(
                    module, "resolve_yasser_ayah_ctc_boundaries",
                    side_effect=[(0.0, 5.0), ValueError("unsupported CTC transcript character")],
                ),
            ):
                durations, processed, files, alignment_files, alignment_offsets = (
                    module.prepare_yasser_verse_files(
                        12, [1, 2], root / "candidate",
                        max_combined_seconds=60.0,
                    )
                )

            self.assertEqual(durations, {1: 5.0, 2: 5.0})
            self.assertEqual(processed, {"1": 5.0, "2": 5.0})
            self.assertEqual(set(files), {"1", "2"})
            self.assertEqual(set(alignment_files), {"1", "2"})
            self.assertEqual(alignment_offsets, {"1": 0.0, "2": 5.0})
            self.assertTrue((root / "candidate" / "yasser_ayahs" / "012_002.mp3").exists())



if __name__ == "__main__":
    unittest.main()
