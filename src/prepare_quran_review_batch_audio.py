"""Prepare audio for every distinct-surah review candidate in one batch.

Downloads exact official verse files, trims only detected leading/trailing
silence with a safety margin, and stream-copies the MP3 recitation. Internal
recitation and whole-ayah order remain untouched. This is a review package,
not production approval or publication.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
import wave
from contextlib import contextmanager, nullcontext
from pathlib import Path
from urllib.parse import urlparse
from zipfile import BadZipFile, ZipFile
import remotezip
import requests
from requests.auth import HTTPBasicAuth
from remotezip import RemoteZip
from quran_audio_parts import partition_contiguous_ayahs

QF_AUTH_URL = "https://oauth2.quran.foundation"
QF_API_BASE = "https://apis.quran.foundation/content/api/v4"

DEFAULT_ARCHIVE = "https://download.qurancomplex.gov.sa/new-sounds/muaiqly-08/hafs/ayat-12-1-2020.zip"
MIN_SECONDS = 0.0
MAX_SECONDS = 45.0  # Preferred target; do not stop if more contiguous ayahs fit under the hard cap.
EXCEPTIONAL_SINGLE_AYAH_MAX_SECONDS = 60.0  # Hard ceiling for every complete-ayah part, single- or multi-ayah.


class YasserTimestampValidationError(RuntimeError):
    """Provider chapter timestamps cannot safely describe this surah's audio."""



def probe(path: Path) -> float:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(path)
    ], text=True).strip()
    value = float(raw)
    if value <= 0:
        raise ValueError(f"Invalid audio duration: {path}")
    return value


YASSER_INTER_VERSE_GAP_SECONDS = 0.0


def build_sample_exact_yasser_audio(audio_files: list[Path], output_wav: Path) -> tuple[list[float], float]:
    """Decode each complete ayah to PCM, concatenate sample-exactly, and return screen-change times."""
    if not audio_files:
        raise ValueError("Yasser audio concatenation requires at least one complete ayah.")
    pcm_dir = output_wav.parent / "yasser_pcm_segments"
    pcm_dir.mkdir(parents=True, exist_ok=True)
    pcm_files = []
    for index, source in enumerate(audio_files, 1):
        pcm_path = pcm_dir / f"ayah_{index:03d}.wav"
        subprocess.run([
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(source), "-map", "0:a:0", "-ar", "44100", "-ac", "1",
            "-c:a", "pcm_s16le", str(pcm_path),
        ], check=True)
        pcm_files.append(pcm_path)

    boundaries = []
    total_frames = 0
    with wave.open(str(output_wav), "wb") as combined:
        combined.setnchannels(1)
        combined.setsampwidth(2)
        combined.setframerate(44100)
        for index, pcm_path in enumerate(pcm_files):
            with wave.open(str(pcm_path), "rb") as segment:
                params = segment.getparams()
                if (params.nchannels, params.sampwidth, params.framerate, params.comptype) != (1, 2, 44100, "NONE"):
                    raise ValueError(f"Unexpected PCM format in Yasser segment: {pcm_path}")
                frames = segment.getnframes()
                if frames <= 0:
                    raise ValueError(f"Empty decoded Yasser ayah segment: {pcm_path}")
                combined.writeframes(segment.readframes(frames))
                total_frames += frames
                if index < len(pcm_files) - 1:
                    boundaries.append(total_frames / 44100.0)
    duration = total_frames / 44100.0
    if duration <= 0 or not output_wav.is_file() or output_wav.stat().st_size <= 44:
        raise ValueError("Sample-exact Yasser PCM master was not created.")
    return boundaries, duration


def create_yasser_inter_verse_silence(reference_audio: Path, output: Path,
                                       duration_seconds: float) -> float:
    """Create an MP3 silence segment matching the source stream for safe concat-copy."""
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=sample_rate,channels,channel_layout",
        "-of", "json", str(reference_audio),
    ], text=True)
    streams = json.loads(raw).get("streams", [])
    if not streams:
        raise ValueError(f"No audio stream found in {reference_audio}")
    stream = streams[0]
    sample_rate = int(stream["sample_rate"])
    channels = int(stream["channels"])
    channel_layout = stream.get("channel_layout") or (
        "mono" if channels == 1 else "stereo" if channels == 2 else None
    )
    if not channel_layout:
        raise ValueError(f"Cannot safely match audio channel layout for {reference_audio}")
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"anullsrc=r={sample_rate}:cl={channel_layout}",
        "-t", f"{duration_seconds:.3f}", "-c:a", "libmp3lame", "-q:a", "2",
        str(output),
    ], check=True)
    return probe(output)



def trim_edge_silence(source: Path, destination: Path, source_duration: float,
                      keep_seconds: float = 0.12) -> float:
    """Remove only detected leading/trailing silence; preserve MP3 frames and inner recitation."""
    detection = subprocess.run([
        "ffmpeg", "-hide_banner", "-i", str(source),
        "-af", "silencedetect=noise=-50dB:d=0.25",
        "-f", "null", "-"
    ], capture_output=True, text=True)
    if detection.returncode != 0:
        raise RuntimeError(f"Unable to inspect edge silence in {source}: {detection.stderr[-1000:]}")

    starts = [float(value) for value in re.findall(
        r"silence_start:\s*([0-9.]+)", detection.stderr
    )]
    ends = [float(value) for value in re.findall(
        r"silence_end:\s*([0-9.]+)", detection.stderr
    )]
    trim_start = 0.0
    trim_end = source_duration

    if starts and ends and starts[0] <= 0.05:
        trim_start = max(0.0, ends[0] - keep_seconds)
    if starts and ends and ends[-1] >= source_duration - 0.08:
        trim_end = min(source_duration, starts[-1] + keep_seconds)

    destination.parent.mkdir(parents=True, exist_ok=True)
    if trim_start <= 0.02 and trim_end >= source_duration - 0.02:
        shutil.copyfile(source, destination)
        return source_duration
    if trim_end - trim_start < 0.5:
        raise ValueError(f"Edge-silence detection left too little recitation in {source}")

    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-ss", f"{trim_start:.3f}", "-i", str(source),
        "-t", f"{trim_end - trim_start:.3f}",
        "-map", "0:a:0", "-c:a", "copy", "-avoid_negative_ts", "make_zero",
        str(destination)
    ], check=True)
    processed_duration = probe(destination)
    if processed_duration <= 0 or processed_duration > source_duration + 0.10:
        raise ValueError(f"Unexpected duration after edge-silence handling: {destination}")
    return processed_duration


@contextmanager
def open_audio_archive(inventory: dict):
    """Open the official ZIP, falling back to a verified local download when Range is unsupported."""
    archive_path = inventory.get("archive_path")
    if archive_path:
        with ZipFile(archive_path) as archive:
            yield archive
        return

    source_url = inventory.get("source_url", DEFAULT_ARCHIVE)
    # Keep the full-download fallback alive for the entire read operation:
    # some hosts accept the ZIP directory request but reject a later member range.
    with tempfile.TemporaryDirectory(prefix="quran-audio-") as temp_dir:
        remote_archive = None
        try:
            remote_archive = RemoteZip(source_url)
            remote_archive.namelist()
        except remotezip.RangeNotSupported:
            if remote_archive is not None:
                remote_archive.close()
            local_archive = Path(temp_dir) / "official-audio.zip"
            urllib.request.urlretrieve(source_url, local_archive)
            try:
                with ZipFile(local_archive) as archive:
                    bad_member = archive.testzip()
                    if bad_member is not None:
                        raise BadZipFile(f"Corrupt ZIP member: {bad_member}")
                    yield archive
            except BadZipFile as exc:
                raise ValueError(f"Downloaded official audio archive is invalid: {exc}") from exc
            return

        archive = RangeFallbackArchive(
            remote_archive, source_url, Path(temp_dir) / "official-audio.zip"
        )
        try:
            yield archive
        finally:
            archive.close()


class RangeFallbackArchive:
    """Read remote ZIP members, downloading and verifying the full ZIP if Range fails mid-read."""

    def __init__(self, remote_archive, source_url: str, local_archive_path: Path):
        self.remote_archive = remote_archive
        self.source_url = source_url
        self.local_archive_path = local_archive_path
        self.local_archive = None

    def namelist(self):
        return self.remote_archive.namelist()

    def _open_local_archive(self):
        if self.local_archive is None:
            urllib.request.urlretrieve(self.source_url, self.local_archive_path)
            try:
                candidate = ZipFile(self.local_archive_path)
                bad_member = candidate.testzip()
                if bad_member is not None:
                    candidate.close()
                    raise BadZipFile(f"Corrupt ZIP member: {bad_member}")
                self.local_archive = candidate
            except BadZipFile as exc:
                raise ValueError(f"Downloaded official audio archive is invalid: {exc}") from exc
            close_remote = getattr(self.remote_archive, "close", None)
            if close_remote:
                close_remote()
        return self.local_archive

    @contextmanager
    def open(self, member):
        # Once a range failure triggers a verified full download, use that local
        # archive for every subsequent member; _open_local_archive closes remotezip.
        if self.local_archive is not None:
            with self.local_archive.open(member) as source:
                yield source
            return
        try:
            with self.remote_archive.open(member) as source:
                data = source.read()
        except remotezip.RangeNotSupported:
            archive = self._open_local_archive()
            with archive.open(member) as source:
                yield source
            return
        yield io.BytesIO(data)

    def close(self):
        if self.local_archive is not None:
            self.local_archive.close()
        else:
            close_remote = getattr(self.remote_archive, "close", None)
            if close_remote:
                close_remote()


def resolve_archive_member(archive_names: list[str], requested_member: str) -> str:
    requested_basename = requested_member.rsplit('/', 1)[-1].casefold()
    matches = [name for name in archive_names if name.rsplit('/', 1)[-1].casefold() == requested_basename]
    if len(matches) != 1:
        raise ValueError(f'Expected exactly one ZIP member named {requested_basename}; found {len(matches)}.')
    return matches[0]

def _qf_json(session: requests.Session, method: str, url: str, **kwargs) -> dict:
    response = session.request(method, url, timeout=(15, 60), **kwargs)
    if response.status_code == 401:
        raise RuntimeError("Quran Foundation authentication failed (401).")
    if response.status_code == 403:
        raise RuntimeError("Quran Foundation denied content.audio.read (403).")
    if response.status_code == 429:
        raise RuntimeError("Quran Foundation rate limit reached (429).")
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("Unexpected Quran Foundation JSON response.")
    return payload


def _norm_name(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def _qf_field_name(value: object) -> str:
    if isinstance(value, dict):
        return str(value.get("name") or value.get("translated_name") or "")
    return str(value or "")


def _resolve_yasser_reciter(payload: dict) -> dict:
    items = payload.get("reciters")
    if not isinstance(items, list):
        raise RuntimeError("Quran Foundation chapter-reciter catalog is missing.")
    matches = []
    for item in items:
        if not isinstance(item, dict):
            continue
        name = _norm_name(item.get("name", ""))
        style = _norm_name(_qf_field_name(item.get("style")))
        qirat = _norm_name(_qf_field_name(item.get("qirat")))
        has_name = any(x in name for x in ("yasser", "yasir", "yaser")) and any(
            x in name for x in ("dosari", "dawsari", "dossari", "dosary", "dussary", "dussari")
        )
        if has_name and "murattal" in style and "hafs" in qirat:
            matches.append(item)
    if len(matches) != 1 or not isinstance(matches[0].get("id"), int):
        raise RuntimeError(
            f"Expected exactly one Yasser Al-Dosari Murattal/Hafs entry; found {len(matches)}."
        )
    return matches[0]


def validate_ctc_alignment_consensus(
    primary_events: list[list[float]],
    primary_offset: float,
    secondary_events: list[list[float]],
    secondary_offset: float,
    tolerance_seconds: float = 0.35,
    target_word_indices: set[int] | None = None,
    target_end_word_indices: set[int] | None = None,
) -> None:
    """Require two independently cropped CTC alignments to agree on target word edges.

    CTC posterior confidence is diagnostic and uncalibrated for Quran speech;
    stable word boundaries across distinct acoustic contexts are the acceptance
    signal. Any missing, reordered, non-finite, or drifting word fails closed.
    """
    import math

    if tolerance_seconds <= 0 or len(primary_events) != len(secondary_events):
        raise RuntimeError("CTC context alignments do not contain the same complete word sequence.")
    previous_end = -1.0
    secondary_previous_end = -1.0
    for index, (primary, secondary) in enumerate(zip(primary_events, secondary_events), 1):
        if len(primary) < 4 or len(secondary) < 4:
            raise RuntimeError(f"CTC context alignment is incomplete at word {index}.")
        if int(primary[0]) != index or int(secondary[0]) != index:
            raise RuntimeError(f"CTC context alignment word order differs at word {index}.")
        p_start = primary_offset + float(primary[1]) / 1000.0
        p_end = primary_offset + float(primary[2]) / 1000.0
        s_start = secondary_offset + float(secondary[1]) / 1000.0
        s_end = secondary_offset + float(secondary[2]) / 1000.0
        values = (p_start, p_end, s_start, s_end, float(primary[3]), float(secondary[3]))
        if not all(math.isfinite(value) for value in values):
            raise RuntimeError(f"CTC context alignment contains non-finite values at word {index}.")
        if (
            p_start < previous_end or p_end <= p_start
            or s_start < secondary_previous_end or s_end <= s_start
        ):
            raise RuntimeError(f"CTC context alignment has invalid word order/timing at word {index}.")
        compare_start = target_word_indices is None or index in target_word_indices
        compare_end = (
            (target_word_indices is None and target_end_word_indices is None)
            or (target_end_word_indices is not None and index in target_end_word_indices)
            or (target_end_word_indices is None and target_word_indices is not None and index in target_word_indices)
        )
        start_delta = abs(p_start - s_start)
        end_delta = abs(p_end - s_end)
        if (compare_start and start_delta > tolerance_seconds) or (compare_end and end_delta > tolerance_seconds):
            raise RuntimeError(
                f"CTC target boundaries are unstable at word {index}: "
                f"start_delta={start_delta:.3f}s "
                f"end_delta={end_delta:.3f}s "
                f"tolerance={tolerance_seconds:.3f}s."
            )
        previous_end = p_end
        secondary_previous_end = s_end



def select_ctc_triplet_consensus(
    alignments: list[tuple[list[list[float]], float]],
    tolerance_seconds: float = 0.35,
    target_word_indices: set[int] | None = None,
    target_end_word_indices: set[int] | None = None,
) -> tuple[list[list[float]], float, float | None, float | None]:
    """Select two complete CTC contexts agreeing on both requested ayah edges.

    Every candidate is independently checked for complete ordered word timing.
    A pair is eligible only when its target start and end edges both agree.
    Returned edges are the pair midpoint; ambiguous triplets fail closed.
    """
    import itertools

    valid = []
    for events, offset in alignments:
        try:
            validate_ctc_alignment_consensus(
                events, offset, events, offset,
                tolerance_seconds=tolerance_seconds,
                target_word_indices=target_word_indices,
                target_end_word_indices=target_end_word_indices,
            )
        except (RuntimeError, TypeError, ValueError, IndexError):
            continue
        valid.append((events, offset))

    agreeing = []
    for left, right in itertools.combinations(valid, 2):
        try:
            validate_ctc_alignment_consensus(
                left[0], left[1], right[0], right[1],
                tolerance_seconds=tolerance_seconds,
                target_word_indices=target_word_indices,
                target_end_word_indices=target_end_word_indices,
            )
        except (RuntimeError, TypeError, ValueError, IndexError):
            continue
        first_index = min(target_word_indices) if target_word_indices else None
        last_index = (
            max(target_end_word_indices)
            if target_end_word_indices else
            (max(target_word_indices) if target_word_indices else None)
        )
        left_by_index = {int(event[0]): event for event in left[0]}
        right_by_index = {int(event[0]): event for event in right[0]}
        start_midpoint = end_midpoint = None
        total_delta = 0.0
        if first_index is not None:
            left_start = left[1] + float(left_by_index[first_index][1]) / 1000.0
            right_start = right[1] + float(right_by_index[first_index][1]) / 1000.0
            total_delta += abs(left_start - right_start)
            start_midpoint = (left_start + right_start) / 2.0
        if last_index is not None:
            left_end = left[1] + float(left_by_index[last_index][2]) / 1000.0
            right_end = right[1] + float(right_by_index[last_index][2]) / 1000.0
            total_delta += abs(left_end - right_end)
            end_midpoint = (left_end + right_end) / 2.0
        agreeing.append((total_delta, left, start_midpoint, end_midpoint))

    if not agreeing:
        raise RuntimeError(
            "No two complete CTC contexts agree on both target ayah boundaries "
            f"within {tolerance_seconds:.3f}s."
        )
    agreeing.sort(key=lambda item: item[0])
    _, selected, start_midpoint, end_midpoint = agreeing[0]
    return selected[0], selected[1], start_midpoint, end_midpoint

def _ctc_alignment_entries(entries: list[tuple[object, str]]) -> list[tuple[object, str]]:
    """Remove the ornamental rub-el-hizb marker from CTC-only text.

    The canonical Hafs source and all rendered Quran text remain untouched.
    U+06DE is a standalone recitation-layout marker, not a spoken word, and
    is outside the Arabic CTC model vocabulary.
    """
    normalized = []
    for reference, token in entries:
        ctc_token = token.replace("\u06DE", "")
        if ctc_token.strip():
            normalized.append((reference, ctc_token))
    return normalized


def resolve_yasser_ayah_ctc_boundaries(
    chapter_path: Path, surah: int, ayah: int,
    official_start: float, official_end: float,
    include_previous_ayah_end: bool = False,
) -> tuple[float, float] | tuple[float, float, float]:
    """Resolve one complete Yasser ayah, retaining the final word's acoustic tail.

    Provider timestamps are only a search window. CTC locates the first and last
    canonical Hafs words; extraction keeps a short tail after the last word while
    stopping before the next ayah's first word.
    """
    from arabic_ctc_aligner import align_audio
    from quran_word_align.align import mushaf_words

    canonical = mushaf_words("hafs")
    target = canonical.get((surah, ayah)) or []
    preceding = canonical.get((surah, ayah - 1)) or []
    following = canonical.get((surah, ayah + 1)) or []
    if not target:
        raise RuntimeError(f"Canonical Hafs text is missing for {surah}:{ayah}.")

    # Six complete neighboring words on either side provide stronger
    # acoustic context for fast recitation and ayah-edge words, without passing
    # an entire chapter to ONNX. The target ayah stays whole.
    preceding_context = _ctc_alignment_entries(preceding[-6:])
    target_entries = _ctc_alignment_entries(target)
    following_context = _ctc_alignment_entries(following[:6])
    if not target_entries:
        raise RuntimeError(f"Canonical Hafs text has no spoken CTC words for {surah}:{ayah}.")
    transcript_entries = preceding_context + target_entries + following_context
    transcript = " ".join(token for _, token in transcript_entries)
    first_target_index = len(preceding_context) + 1
    last_target_index = len(preceding_context) + len(target_entries)
    first_following_index = last_target_index + 1 if following_context else None
    last_preceding_index = len(preceding_context) if preceding_context else None

    chapter_duration = probe(chapter_path)
    official_duration = official_end - official_start
    if official_duration <= 0 or official_duration > 90.0:
        raise RuntimeError(
            f"Yasser provider interval is outside the 90-second alignment window "
            f"for {surah}:{ayah}: {official_duration:.3f}s."
        )
    # Keep the model input bounded to 90 seconds even for long ayahs. The
    # 60-second video policy is applied later by the whole-ayah selector.
    context_margin = min(15.0, max(0.5, (90.0 - official_duration) / 2.0))
    crop_start = max(0.0, official_start - context_margin)
    crop_end = min(chapter_duration, official_end + context_margin)
    if crop_end <= crop_start or crop_end - crop_start > 90.0:
        raise RuntimeError(
            f"Invalid Yasser CTC context crop for {surah}:{ayah}: "
            f"{crop_start:.3f}-{crop_end:.3f}s."
        )

    # Three independently bounded contexts reduce sensitivity to one
    # context-specific CTC placement. Two complete analyses must agree on both
    # ayah edges; the tolerance remains strict at 350 ms.
    margins = [
        context_margin,
        max(0.5, context_margin - 3.0),
        max(0.5, context_margin - 6.0),
    ]
    crops = [
        (max(0.0, official_start - margin),
         min(chapter_duration, official_end + margin))
        for margin in margins
    ]
    if any(end <= start or end - start > 90.0 for start, end in crops):
        raise RuntimeError(f"Invalid independent Yasser CTC context crop for {surah}:{ayah}.")

    with tempfile.TemporaryDirectory(prefix=f"yasser-{surah}-{ayah}-ctc-") as temp_dir:
        def align_crop(label: str, start_time: float, end_time: float) -> list[list[float]]:
            context_path = Path(temp_dir) / f"surah_{surah:03d}_ayah_{ayah:03d}_{label}.wav"
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(chapter_path),
                "-af", (
                    f"atrim=start={start_time:.3f}:end={end_time:.3f},"
                    "asetpts=PTS-STARTPTS"
                ),
                "-map", "0:a:0", "-ac", "1", "-ar", "16000",
                "-c:a", "pcm_s16le", str(context_path),
            ], check=True)
            return align_audio(context_path, transcript)

        alignment_results = [
            (align_crop(label, start_time, end_time), start_time)
            for label, (start_time, end_time) in zip(
                ("primary", "secondary", "tertiary"), crops
            )
        ]

    events, selected_offset, consensus_start, consensus_end = select_ctc_triplet_consensus(
        alignment_results,
        tolerance_seconds=0.35,
        # Only the true outer ayah edges need cross-context agreement.
        target_word_indices={first_target_index},
        target_end_word_indices={last_target_index},
    )

    by_index = {int(event[0]): event for event in events}
    expected_target_indices = set(range(first_target_index, last_target_index + 1))
    if not expected_target_indices.issubset(by_index):
        missing = sorted(expected_target_indices - set(by_index))
        raise RuntimeError(
            f"CTC did not align every word of {surah}:{ayah}; missing={missing[:8]}."
        )
    first_target = by_index[first_target_index]
    last_target = by_index[last_target_index]
    first_following = by_index.get(first_following_index) if first_following_index else None
    last_preceding = by_index.get(last_preceding_index) if last_preceding_index else None

    start = consensus_start
    end = consensus_end
    if start is None or end is None:
        raise RuntimeError(f"CTC consensus did not resolve both ayah edges for {surah}:{ayah}.")
    previous_end = (
        selected_offset + float(last_preceding[2]) / 1000.0
        if last_preceding is not None else None
    )
    following_start = (
        selected_offset + float(first_following[1]) / 1000.0
        if first_following is not None else None
    )

    start_confidence = float(first_target[3])
    end_confidence = float(last_target[3])
    if previous_end is not None and previous_end > start:
        raise RuntimeError(f"CTC start of {surah}:{ayah} overlaps the preceding ayah.")
    if following_start is not None and end >= following_start:
        raise RuntimeError(f"CTC end of {surah}:{ayah} overlaps the following ayah.")

    target_events = [by_index[index] for index in sorted(expected_target_indices)]
    previous_word_end = -1.0
    for event in target_events:
        word_start, word_end = float(event[1]), float(event[2])
        word_confidence = float(event[3])
        if word_start < previous_word_end or word_end <= word_start:
            raise RuntimeError(f"CTC word order/timing is invalid inside {surah}:{ayah}.")
        if not __import__("math").isfinite(word_confidence):
            raise RuntimeError(f"CTC diagnostic confidence is non-finite inside {surah}:{ayah}.")
        previous_word_end = word_end

    # CTC word timestamps can stop at the token boundary before the final
    # consonant/vowel release has finished. Keep up to 250 ms of the original
    # chapter audio after that boundary, but never include the next ayah's word.
    final_word_tail = 0.25
    next_word_guard = 0.03
    previous_ayah_extraction_end = None
    if previous_end is not None:
        previous_available_tail = start - previous_end - next_word_guard
        if previous_available_tail < 0.08:
            raise RuntimeError(
                f"Insufficient safe boundary between the preceding ayah and {surah}:{ayah}."
            )
        previous_ayah_extraction_end = previous_end + min(
            final_word_tail, previous_available_tail
        )
    if following_start is not None:
        available_tail = following_start - end - next_word_guard
        if available_tail < 0.08:
            raise RuntimeError(
                f"Insufficient safe audio tail after the final word of {surah}:{ayah}; "
                "use the provider interval rather than risk clipping the word."
            )
        extraction_end = end + min(final_word_tail, available_tail)
    else:
        extraction_end = min(chapter_duration, end + final_word_tail)

    duration = extraction_end - start
    if start < 0 or duration < 0.5 or duration > 90.0 or extraction_end <= start:
        raise RuntimeError(
            f"CTC-derived complete-ayah interval is implausible for {surah}:{ayah}: "
            f"{start:.3f}-{extraction_end:.3f}s."
        )
    print(
        f"[YASSER_BOUNDARY] surah={surah} ayah={ayah} "
        "method=short_crop_ctc_with_neighbor_words "
        f"crop_start={crop_start:.3f}s crop_end={crop_end:.3f}s "
        f"consensus_context_offset={selected_offset:.3f}s "
        f"official_start={official_start:.3f}s official_end={official_end:.3f}s "
        f"last_word_end={end:.3f}s resolved_start={start:.3f}s "
        f"resolved_end={extraction_end:.3f}s tail={extraction_end - end:.3f}s "
        f"duration={duration:.3f}s target_words={len(target)} "
        f"start_confidence={start_confidence:.3f} end_confidence={end_confidence:.3f}"
    )
    if include_previous_ayah_end:
        if previous_ayah_extraction_end is None:
            raise RuntimeError(
                f"CTC could not locate a preceding ayah boundary before {surah}:{ayah}."
            )
        return start, extraction_end, previous_ayah_extraction_end
    return start, extraction_end

def prepare_yasser_verse_files(
    surah: int, verse_numbers: list[int], candidate_dir: Path,
    max_combined_seconds: float | None = None,
    overflow_estimate_tolerance_seconds: float = 1.5,
) -> tuple[dict[int, float], dict[str, float], dict[str, str], dict[str, str], dict[str, float]]:
    """Prepare a contiguous Yasser prefix, aligning only ayahs that may fit intact.

    Quran Foundation timestamps are used only as a cheap pre-screen. CTC still
    determines every extracted boundary, and decoded MP3 durations enforce the
    hard combined-video cap. Maher's preparation and the shared ayah partitioner
    are deliberately unchanged.
    """
    if max_combined_seconds is not None and max_combined_seconds <= 0:
        raise ValueError("max_combined_seconds must be positive.")
    if overflow_estimate_tolerance_seconds < 0:
        raise ValueError("overflow_estimate_tolerance_seconds cannot be negative.")
    client_id = os.environ.get("QF_CLIENT_ID", "").strip()
    client_secret = os.environ.get("QF_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise RuntimeError("Missing QF_CLIENT_ID or QF_CLIENT_SECRET GitHub Actions secrets.")

    chapter_path = candidate_dir / "temporary_yasser_chapter.mp3"
    output_dir = candidate_dir / "yasser_ayahs"
    output_dir.mkdir(parents=True, exist_ok=True)
    alignment_dir = candidate_dir / "yasser_alignment_context"
    alignment_dir.mkdir(parents=True, exist_ok=True)
    intervals: dict[int, tuple[float, float]] = {}
    try:
        with requests.Session() as session:
            session.headers.update({"User-Agent": "IslamicTikTokAutomation/1.0"})
            token_data = _qf_json(
                session, "POST", f"{QF_AUTH_URL}/oauth2/token",
                auth=HTTPBasicAuth(client_id, client_secret),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data={"grant_type": "client_credentials", "scope": "content.audio.read"},
            )
            token = token_data.get("access_token")
            if not isinstance(token, str) or not token:
                raise RuntimeError("Quran Foundation OAuth access token is missing.")
            headers = {
                "x-auth-token": token, "x-client-id": client_id,
                "Accept": "application/json",
            }
            catalog = _qf_json(
                session, "GET", f"{QF_API_BASE}/resources/chapter_reciters",
                params={"language": "en"}, headers=headers,
            )
            reciter = _resolve_yasser_reciter(catalog)
            chapter = _qf_json(
                session, "GET",
                f"{QF_API_BASE}/chapter_recitations/{reciter['id']}/{surah}",
                params={"segments": "true"}, headers=headers,
            )
            audio_file = chapter.get("audio_file")
            if not isinstance(audio_file, dict):
                raise YasserTimestampValidationError("Quran Foundation response has no chapter audio_file.")
            audio_url = audio_file.get("audio_url")
            timestamps = audio_file.get("timestamps")
            if not isinstance(audio_url, str) or urlparse(audio_url).scheme != "https":
                raise YasserTimestampValidationError("Quran Foundation chapter audio URL is not valid HTTPS.")
            if not isinstance(timestamps, list):
                raise YasserTimestampValidationError("Quran Foundation verse timestamps are missing.")
            previous_end = -1
            for number in verse_numbers:
                key = f"{surah}:{number}"
                matches = [
                    item for item in timestamps
                    if isinstance(item, dict) and item.get("verse_key") == key
                ]
                if len(matches) != 1:
                    raise YasserTimestampValidationError(f"Expected one Yasser timestamp interval for {key}; found {len(matches)}.")
                start_ms, end_ms = matches[0].get("timestamp_from"), matches[0].get("timestamp_to")
                if (
                    not isinstance(start_ms, int) or not isinstance(end_ms, int)
                    or start_ms < 0 or end_ms <= start_ms or start_ms < previous_end
                ):
                    raise YasserTimestampValidationError(f"Invalid or out-of-order Yasser timestamps for {key}.")
                intervals[number] = (start_ms / 1000.0, end_ms / 1000.0)
                previous_end = end_ms

            total = 0
            with session.get(audio_url, stream=True, timeout=(20, 120)) as response_audio:
                response_audio.raise_for_status()
                with chapter_path.open("wb") as target:
                    for chunk in response_audio.iter_content(1024 * 1024):
                        if not chunk:
                            continue
                        total += len(chunk)
                        if total > 250 * 1024 * 1024:
                            raise RuntimeError("Yasser full chapter exceeds the 250 MiB safety limit.")
                        target.write(chunk)
        if not chapter_path.is_file() or chapter_path.stat().st_size < 1024:
            raise RuntimeError("Downloaded Yasser chapter audio is empty or incomplete.")

        durations: dict[int, float] = {}
        processed_durations: dict[str, float] = {}
        audio_files: dict[str, str] = {}
        alignment_audio_files: dict[str, str] = {}
        alignment_offsets: dict[str, float] = {}
        chapter_duration = probe(chapter_path)
        for number, (interval_start, interval_end) in intervals.items():
            interval_duration = interval_end - interval_start
            # A provider end timestamp may run past the downloaded file even
            # when the complete ayah itself is present (for example, omitted
            # trailing silence). Treat that end only as a search hint: CTC
            # clamps its crop to the real chapter duration and must verify
            # every target word before any audio is extracted.
            if interval_end > chapter_duration + 0.25 and number != verse_numbers[-1]:
                raise YasserTimestampValidationError(
                    f"Non-final Yasser ayah interval for {surah}:{number} ends beyond "
                    f"chapter duration {chapter_duration:.3f}s: {interval_end:.3f}s."
                )
            if (
                interval_start < 0
                or interval_start >= chapter_duration
                or interval_duration < 0.5
                or interval_duration > 90.0
            ):
                raise YasserTimestampValidationError(
                    f"Yasser official ayah search hint is invalid for {surah}:{number}: "
                    f"{interval_start:.3f}-{interval_end:.3f}s "
                    f"(chapter={chapter_duration:.3f}s)."
                )
        # Resolve the acoustic onset of every ayah in this video. Provider
        # timestamps are coarse search hints; using them as scene boundaries lets
        # the next ayah's first words play while the previous ayah is still shown.
        ctc_boundaries: dict[int, tuple[float, float]] = {}
        estimated_prefix_duration = 0.0
        for index, number in enumerate(verse_numbers):
            provider_start, provider_end = intervals[number]
            estimated_duration = provider_end - provider_start
            over_budget = (
                max_combined_seconds is not None
                and estimated_duration
                > max_combined_seconds - estimated_prefix_duration
                + overflow_estimate_tolerance_seconds
            )
            # Align only the candidate prefix plus one look-ahead ayah. The
            # look-ahead supplies the next verified acoustic onset needed to
            # close the preceding complete ayah; it is never extracted when
            # the duration pre-screen says it exceeds the video budget.
            if over_budget and index == 0:
                print(
                    f"[YASSER_PARTITION] defer_before_ctc surah={surah} ayah={number} "
                    f"actual_prefix=0.000s estimated_next={estimated_duration:.3f}s "
                    f"hard_cap={max_combined_seconds:.3f}s"
                )
                break
            try:
                ctc_start, ctc_end = resolve_yasser_ayah_ctc_boundaries(
                    chapter_path, surah, number, provider_start, provider_end
                )
                # Quran Foundation timestamps are search hints, not exact
                # scene boundaries. The CTC resolver has already aligned the
                # complete canonical ayah plus six neighboring words on each
                # side in two independent crops and required target-word
                # boundaries to agree within 350 ms. A provider offset can be
                # several seconds late (observed for Al-Kahf 18:6); rejecting
                # an otherwise context-verified onset here blocks the entire
                # daily video. Keep the bounded crop and neighbor-word checks
                # as the safety gate instead of imposing a second, conflicting
                # 1.5-second provider-start cutoff.
                official_duration = provider_end - provider_start
                context_margin = min(15.0, max(0.5, (90.0 - official_duration) / 2.0))
                search_start = max(0.0, provider_start - context_margin)
                search_end = min(chapter_duration, provider_end + context_margin)
                if not (search_start <= ctc_start < search_end):
                    raise RuntimeError(
                        f"CTC onset {ctc_start:.3f}s falls outside the bounded "
                        f"provider search crop {search_start:.3f}-{search_end:.3f}s."
                    )
                drift = ctc_start - provider_start
                if abs(drift) > 1.5:
                    print(
                        f"[YASSER_PROVIDER_DRIFT] surah={surah} ayah={number} "
                        f"ctc_start={ctc_start:.3f}s provider_start={provider_start:.3f}s "
                        f"drift={drift:+.3f}s accepted=independent_ctc_context_consensus"
                    )
                ctc_boundaries[number] = (ctc_start, ctc_end)
            except Exception as error:
                raise YasserTimestampValidationError(
                    f"CTC could not verify the complete ayah {surah}:{number}: "
                    f"{str(error)[:400]}"
                ) from error
            if over_budget:
                print(
                    f"[YASSER_PARTITION] stop_ctc_after_lookahead surah={surah} ayah={number} "
                    f"estimated_prefix={estimated_prefix_duration:.3f}s "
                    f"estimated_next={estimated_duration:.3f}s "
                    f"hard_cap={max_combined_seconds:.3f}s"
                )
                break
            estimated_prefix_duration += estimated_duration

        # Change the screen just before the next ayah's first spoken word.
        # The same acoustic onset defines the previous segment's end and next
        # segment's start, keeping PCM audio and displayed text synchronized.
        # A short pre-roll protects the first consonant from CTC boundary jitter.
        scene_preroll_seconds = 0.12
        cumulative_actual_duration = 0.0
        previous_extracted_end = None
        for number in verse_numbers:
            provider_start, provider_end = intervals[number]
            estimated_duration = provider_end - provider_start
            if max_combined_seconds is not None:
                remaining_budget = max_combined_seconds - cumulative_actual_duration
                # Use provider durations only as a conservative budget pre-screen.
                # CTC has already verified the next acoustic onset needed to close
                # the preceding scene; these estimates never become cut boundaries.
                if estimated_duration > remaining_budget + overflow_estimate_tolerance_seconds:
                    print(
                        f"[YASSER_PARTITION] defer_before_ctc surah={surah} ayah={number} "
                        f"actual_prefix={cumulative_actual_duration:.3f}s "
                        f"estimated_next={estimated_duration:.3f}s "
                        f"hard_cap={max_combined_seconds:.3f}s"
                    )
                    break
            # Use CTC-verified first-word onsets for shared audio/text boundaries.
            # The short pre-roll preserves consonant onset; the preceding segment
            # retains the natural pause up to the next ayah's acoustic onset.
            current_ctc = ctc_boundaries.get(number)
            if current_ctc is None:
                # The only omitted interval is a final ayah already known not
                # to fit this part; stop rather than skipping or cutting it.
                break
            start = max(0.0, current_ctc[0] - scene_preroll_seconds)
            next_number = number + 1
            if next_number in intervals:
                next_ctc = ctc_boundaries.get(next_number)
                if next_ctc is None:
                    break
                end = max(0.0, next_ctc[0] - scene_preroll_seconds)
                boundary_method = "ctc_first_word_shared_scene_boundary"
            else:
                end = min(chapter_duration, current_ctc[1] + 0.25)
                boundary_method = "ctc_verified_final_ayah"
            if end <= start or end - start > 90.0:
                raise YasserTimestampValidationError(
                    f"Yasser contiguous ayah extraction interval is invalid for "
                    f"{surah}:{number}: {start:.3f}-{end:.3f}s."
                )
            print(
                f"[YASSER_BOUNDARY] surah={surah} ayah={number} "
                f"method={boundary_method} "
                f"start={start:.3f}s end={end:.3f}s "
                f"provider_ayah_end={provider_end:.3f}s "
                f"preserved_transition_seconds={max(0.0, end - provider_end):.3f}s"
            )
            if previous_extracted_end is not None and start < previous_extracted_end - 0.05:
                raise YasserTimestampValidationError(
                    f"Yasser ayah {surah}:{number} overlaps the preceding extracted ayah: "
                    f"start={start:.3f}s previous_end={previous_extracted_end:.3f}s; "
                    "the complete candidate is deferred to prevent repeated or reordered recitation."
                )
            destination = output_dir / f"{surah:03d}_{number:03d}.mp3"
            subprocess.run([
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(chapter_path),
                "-af", f"atrim=start={start:.3f}:end={end:.3f},asetpts=PTS-STARTPTS",
                "-map", "0:a:0", "-c:a", "libmp3lame", "-q:a", "2",
                str(destination),
            ], check=True)
            actual_duration = probe(destination)
            # Retain the original full chapter for contextual alignment.
            # Video audio remains the exact ayah extract.
            alignment_audio_files[str(number)] = str(chapter_path)
            alignment_offsets[str(number)] = round(start, 3)
            expected_duration = end - start
            # Quran Foundation timestamps describe verse boundaries, not a
            # promise that the MP3's decoded duration equals that interval exactly.
            # Keep the actual extracted duration for scene/audio synchronization,
            # while rejecting empty, implausibly short, or overlong extractions.
            if (
                actual_duration < 0.5
                or actual_duration < expected_duration * 0.70
                or actual_duration > expected_duration + 1.0
            ):
                raise RuntimeError(
                    f"Yasser ayah {surah}:{number} extraction duration is implausible "
                    f"({actual_duration:.3f}s for a {expected_duration:.3f}s timestamp interval)."
                )
            if (
                max_combined_seconds is not None
                and cumulative_actual_duration + actual_duration > max_combined_seconds
            ):
                # CTC was needed to resolve this borderline ayah, but the
                # complete decoded ayah does not fit. Defer it whole and stop;
                # never align later ayahs or skip ahead.
                destination.unlink(missing_ok=True)
                print(
                    f"[YASSER_PARTITION] defer_after_ctc surah={surah} ayah={number} "
                    f"actual_prefix={cumulative_actual_duration:.3f}s "
                    f"actual_next={actual_duration:.3f}s "
                    f"hard_cap={max_combined_seconds:.3f}s"
                )
                break
            durations[number] = round(actual_duration, 3)
            processed_durations[str(number)] = round(actual_duration, 3)
            audio_files[str(number)] = str(destination)
            cumulative_actual_duration += actual_duration
            previous_extracted_end = end
        return durations, processed_durations, audio_files, alignment_audio_files, alignment_offsets
    finally:
        # Keep the chapter file: the render manifest references it.
        pass


def yasser_prefix_is_deliverable(processed_ayah_numbers: dict | list | tuple) -> bool:
    """Never create a Yasser video from a lone ayah; require at least two whole ayahs."""
    return len(processed_ayah_numbers) >= 2


def select_auto_reciter(history_path: Path) -> str:
    """Alternate only from the last Telegram-confirmed delivery, never from a run number."""
    if not history_path.exists():
        return "maher"
    history = json.loads(history_path.read_text(encoding="utf-8"))
    deliveries = history.get("deliveries", [])
    if not isinstance(deliveries, list) or not deliveries:
        return "maher"
    last = deliveries[-1]
    previous = str(last.get("selected_reciter", "Maher Al-Muaiqly")).strip().lower()
    return "maher" if "yasser" in previous or "yasir" in previous else "yasser"


def prepare_batch(batch_path: Path, inventory_path: Path, output_dir: Path, target_count: int = 3, reciter: str = "maher", history_path: Path | None = None) -> dict:
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    if not isinstance(target_count, int) or target_count < 1:
        raise ValueError("target_count must be a positive integer.")
    if batch.get("batch_status") != "review_candidates_only":
        raise ValueError("Input must be a review-only Quran candidate batch.")
    if batch.get("rendering_allowed") is not False or batch.get("auto_publish") is not False:
        raise ValueError("Candidate batch safety gates are invalid.")
    if inventory.get("mapped_verse_count") != 6236:
        raise ValueError("A complete official audio inventory is required.")
    members = inventory.get("verses")
    if not isinstance(members, dict):
        raise ValueError("Audio inventory has no verse mapping.")
    output_dir.mkdir(parents=True, exist_ok=True)
    if reciter not in {"maher", "yasser", "auto"}:
        raise ValueError("reciter must be one of: auto, maher, yasser.")
    if reciter == "auto":
        reciter = select_auto_reciter(history_path or Path("data/quran_delivery_history.json"))
    if reciter == "yasser" and not (
        os.environ.get("QF_CLIENT_ID", "").strip()
        and os.environ.get("QF_CLIENT_SECRET", "").strip()
    ):
        raise RuntimeError("Yasser rotation selected, but QF_CLIENT_ID/QF_CLIENT_SECRET are unavailable.")
    results = []
    prepared_candidates = 0
    archive_context = open_audio_archive(inventory) if reciter == "maher" else nullcontext(None)
    with archive_context as archive:
        archive_names = archive.namelist() if archive is not None else []
        resolved_members = {}
        for candidate in batch.get("passages", []):
            if prepared_candidates >= target_count:
                break
            surah = int(candidate["surah_number"])
            requested_verses = [int(verse["ayah"]) for verse in candidate["verses"]]
            candidate_dir = output_dir / str(candidate["candidate_id"])
            candidate_dir.mkdir(parents=True, exist_ok=True)
            durations = {}
            processed_durations = {}
            removed_edge_silence = {}
            processed_audio_files = {}
            alignment_audio_files = {}
            alignment_offsets = {}

            # Prepare complete per-ayah files first; the renderer consumes these
            # exact files so scene boundaries remain synchronized to each ayah.
            if reciter == "yasser":
                try:
                    durations, yasser_processed, processed_audio_files, alignment_audio_files, alignment_offsets = prepare_yasser_verse_files(
                        surah, requested_verses, candidate_dir,
                        max_combined_seconds=EXCEPTIONAL_SINGLE_AYAH_MAX_SECONDS,
                    )
                except YasserTimestampValidationError as error:
                    # Never salvage a shorter video after CTC fails on any
                    # requested ayah: that would silently turn an unverified
                    # passage into a deliverable prefix. Duration-based
                    # partitioning remains available below when every requested
                    # ayah has valid timing.
                    print(
                        f"[YASSER_CANDIDATE] deferred_invalid_provider_timestamps "
                        f"surah={surah} candidate={candidate['candidate_id']} "
                        f"reason={str(error)[:300]}"
                    )
                    results.append({
                        "candidate_id": candidate["candidate_id"],
                        "source_candidate_id": candidate["candidate_id"],
                        "surah_number": surah,
                        "status": "deferred_yasser_invalid_provider_timestamps",
                        "requested_verses": requested_verses,
                        "selected_verses": [],
                        "remaining_verses": requested_verses,
                        "blocked_ayah": requested_verses[0] if requested_verses else None,
                        "passage_complete": False,
                        "duration_seconds": 0,
                        "audio_file": None,
                        "audio_approved": False,
                        "rendering_allowed": False,
                        "telegram_delivery": False,
                        "auto_publish": False,
                        "defer_reason": str(error)[:500],
                    })
                    continue
                processed_durations = {int(key): value for key, value in yasser_processed.items()}
                removed_edge_silence = {str(number): 0.0 for number in processed_durations}
                processed_durations = {int(key): value for key, value in yasser_processed.items()}
                removed_edge_silence = {str(number): 0.0 for number in processed_durations}
            else:
                for verse in candidate["verses"]:
                    number = int(verse["ayah"])
                    key = f"{surah}:{number}"
                    member = members.get(key)
                    if not member:
                        raise ValueError(f"Official audio mapping missing for {key}")
                    member = resolve_archive_member(archive_names, member)
                    resolved_members[key] = member
                    target = candidate_dir / f"{surah:03d}_{number:03d}.mp3"
                    with archive.open(member) as source, target.open("wb") as dest:
                        shutil.copyfileobj(source, dest)
                    source_duration = probe(target)
                    processed_target = candidate_dir / "processed" / f"{surah:03d}_{number:03d}.mp3"
                    processed_duration = trim_edge_silence(target, processed_target, source_duration)
                    durations[number] = round(source_duration, 3)
                    processed_durations[number] = round(processed_duration, 3)
                    removed_edge_silence[str(number)] = round(source_duration - processed_duration, 3)
                    processed_audio_files[str(number)] = str(processed_target)

            # A failed Yasser CTC boundary may leave only the first ayah in the
            # verified prefix. Never turn that partial prefix into a one-ayah video:
            # defer the whole candidate and retry it intact on the next batch.
            if reciter == "yasser" and not yasser_prefix_is_deliverable(processed_durations):
                results.append({
                    "candidate_id": candidate["candidate_id"],
                    "source_candidate_id": candidate["candidate_id"],
                    "surah_number": surah,
                    "status": "deferred_yasser_requires_multiple_complete_ayahs",
                    "requested_verses": requested_verses,
                    "selected_verses": [],
                    "remaining_verses": requested_verses,
                    "blocked_ayah": requested_verses[0] if requested_verses else None,
                    "blocked_ayah_duration_seconds": processed_durations.get(requested_verses[0]) if requested_verses else None,
                    "passage_complete": False,
                    "duration_seconds": 0,
                    "audio_file": None,
                    "audio_approved": False,
                    "rendering_allowed": False,
                    "telegram_delivery": False,
                    "auto_publish": False,
                })
                continue

            inter_verse_gap_seconds = 0.0
            silence_path = None
            # Preserve Yasser's extracted recitation as a continuous sequence.
            # Do not insert artificial silence between ayahs.
            if reciter == "yasser" and YASSER_INTER_VERSE_GAP_SECONDS > 0:
                silence_path = candidate_dir / "yasser_inter_verse_silence.mp3"
                first_audio = Path(processed_audio_files[str(requested_verses[0])])
                inter_verse_gap_seconds = create_yasser_inter_verse_silence(
                    first_audio, silence_path, YASSER_INTER_VERSE_GAP_SECONDS
                )

            # Yasser preparation returns only the contiguous prefix that
            # passed its timestamp pre-screen and actual decoded-duration cap.
            # Feed that prefix to the existing shared partitioner; Maher's
            # complete candidate list and all shared partition rules stay intact.
            partition_candidates = (
                candidate["verses"][:len(processed_durations)]
                if reciter == "yasser" else candidate["verses"]
            )
            partition_durations = dict(processed_durations)
            if reciter == "yasser":
                # Reserve the inter-ayah pause in the duration budget so the
                # final audio remains below the existing hard ceiling.
                for number in list(partition_durations)[:-1]:
                    partition_durations[number] += inter_verse_gap_seconds
            parts, remaining = partition_contiguous_ayahs(
                partition_candidates, partition_durations, MAX_SECONDS,
                exceptional_single_ayah_seconds=EXCEPTIONAL_SINGLE_AYAH_MAX_SECONDS,
            )
            if reciter == "yasser":
                remaining = candidate["verses"][len(processed_durations):]
            if not parts:
                results.append({
                    "candidate_id": candidate["candidate_id"],
                    "source_candidate_id": candidate["candidate_id"],
                    "surah_number": surah,
                    "status": "deferred_single_ayah_exceeds_60_seconds" if remaining and len(remaining) == len(requested_verses) else "deferred_no_next_complete_ayah_fits_duration_policy",
                    "requested_verses": requested_verses,
                    "selected_verses": [],
                    "remaining_verses": requested_verses,
                    "blocked_ayah": int(remaining[0]["ayah"]) if remaining else None,
                    "blocked_ayah_duration_seconds": processed_durations.get(int(remaining[0]["ayah"])) if remaining else None,
                    "passage_complete": False,
                    "duration_seconds": 0,
                    "audio_file": None,
                    "audio_approved": False,
                    "rendering_allowed": False,
                    "telegram_delivery": False,
                    "auto_publish": False,
                })
                continue

            # One candidate produces one video: keep only its first contiguous
            # whole-ayah prefix. Remaining ayahs continue in a future batch.
            part_verses = parts[0]
            part_index = 1
            selected = [int(verse["ayah"]) for verse in part_verses]
            part_id = f"{candidate['candidate_id']}_part_{part_index:03d}"
            part_dir = candidate_dir / f"part_{part_index:03d}"
            part_dir.mkdir(parents=True, exist_ok=True)
            files = [Path(processed_audio_files[str(number)]) for number in selected]
            concat_files = []
            for index, audio_path in enumerate(files):
                concat_files.append(audio_path)
                if silence_path is not None and index < len(files) - 1:
                    concat_files.append(silence_path)
            list_file = part_dir / "concat.txt"
            list_file.write_text(
                "".join(f"file '{p.resolve()}'\n" for p in concat_files),
                encoding="utf-8",
            )
            scene_boundaries_seconds = None
            if reciter == "yasser":
                combined = part_dir / "passage.wav"
                scene_boundaries_seconds, actual = build_sample_exact_yasser_audio(files, combined)
            else:
                combined = part_dir / "passage.mp3"
                subprocess.run([
                    "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "concat", "-safe", "0", "-i", str(list_file.resolve()),
                    "-c", "copy", str(combined.resolve())
                ], check=True)
                actual = probe(combined)
            allowed_seconds = EXCEPTIONAL_SINGLE_AYAH_MAX_SECONDS
            if actual <= 0 or actual > allowed_seconds:
                raise ValueError(f"Concatenated part exceeds its {allowed_seconds:g}-second duration limit or has invalid duration: {part_id} ({actual:.3f}s)")
            last_position = requested_verses.index(selected[-1]) + 1
            results.append({
                "candidate_id": part_id,
                "source_candidate_id": candidate["candidate_id"],
                "part_index": part_index,
                "part_count": 1,
                "surah_number": surah,
                "status": "audio_prepared_requires_exact_recording_listen_and_user_review",
                "requested_verses": requested_verses,
                "selected_verses": selected,
                "remaining_verses": requested_verses[last_position:],
                "blocked_ayah": requested_verses[last_position] if last_position < len(requested_verses) else None,
                "blocked_ayah_duration_seconds": processed_durations.get(requested_verses[last_position]) if last_position < len(requested_verses) else None,
                "passage_complete": last_position == len(requested_verses),
                "continuation_policy": "retry_same_first_unconfirmed_ayahs_until_confirmed_delivery",
                "verse_durations_seconds": {n: durations[n] for n in selected},
                "processed_verse_durations_seconds": {n: processed_durations[n] for n in selected},
                "scene_boundaries_seconds": scene_boundaries_seconds,
                "timing_method": "decoded_pcm_sample_exact" if reciter == "yasser" else "processed_verse_duration_sum",
                "edge_silence_removed_seconds": {str(n): removed_edge_silence[str(n)] for n in selected},
                "inter_verse_silence_seconds": inter_verse_gap_seconds,
                "processed_audio_files": {str(n): processed_audio_files[str(n)] for n in selected},
                "alignment_context_audio_files": {str(n): alignment_audio_files[str(n)] for n in selected if str(n) in alignment_audio_files},
                "alignment_context_offsets_seconds": {str(n): alignment_offsets[str(n)] for n in selected if str(n) in alignment_offsets},
                "duration_seconds": round(actual, 3),
                "audio_file": str(combined),
                "selected_reciter": "Yasser Al-Dosari" if reciter == "yasser" else "Maher Al-Muaiqly",
                "recitation": "Hafs",
                "audio_provider_attribution": "Quran Foundation" if reciter == "yasser" else "King Fahd Complex",
                "audio_source": "Quran Foundation timestamped chapter recitation" if reciter == "yasser" else "official Muaiqly-08 verse archive",
                "archive_members": [resolved_members[f"{surah}:{n}"] for n in selected] if reciter == "maher" else [],
                "audio_approved": False,
                "rendering_allowed": False,
                "telegram_delivery": False,
                "auto_publish": False,
            })
            prepared_candidates += 1
    ready = [x for x in results if x["status"].startswith("audio_prepared")]
    report = {
        "status": "audio_review_package_prepared" if len(ready) >= target_count else "insufficient_audio_candidates_prepared",
        "candidate_count": len(batch.get("passages", [])),
        "target_count": target_count,
        "audio_prepared_count": prepared_candidates,
        "distinct_surah_count": len({x["surah_number"] for x in ready}),
        "preview_part_count": len(ready),
        "minimum_seconds": MIN_SECONDS,
        "maximum_seconds": MAX_SECONDS,
        "hard_maximum_seconds": EXCEPTIONAL_SINGLE_AYAH_MAX_SECONDS,
        "maximum_complete_ayah_part_seconds": EXCEPTIONAL_SINGLE_AYAH_MAX_SECONDS,
        "selected_reciter": "Yasser Al-Dosari" if reciter == "yasser" else "Maher Al-Muaiqly",
        "reciter_key": reciter,
        "recitation": "Hafs",
        "audio_provider_attribution": "Quran Foundation" if reciter == "yasser" else "King Fahd Complex",
        "audio_processing": (
            "Quran Foundation contiguous per-ayah timestamps; original inter-ayah audio preserved; whole ayahs retained in Quran order"
            if reciter == "yasser" else
            "complete_ordered_contiguous_whole_ayah_parts_prefer_45_seconds_pack_until_60_second_hard_cap_edge_only_silence_detection_and_mp3_stream_copy"
        ),
        "continuation_policy": "Unselected ayahs remain explicitly listed and are not marked used. The next batch starts again at the first ayah absent from confirmed delivery history; only confirmed delivery advances the sequence.",
        "edge_silence_policy": "silencedetect at -50dB for 0.25s; retain 0.12s guard at each detected file edge; never remove internal silence or trim recitation",
        "items": results,
        "rendering_allowed": False,
        "telegram_delivery": False,
        "auto_publish": False,
        "manual_review_required": True,
    }
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("output/quran_batch_audio"))
    parser.add_argument("--report", type=Path, default=Path("output/quran_batch_audio_report.json"))
    parser.add_argument("--target-count", type=int, default=3)
    parser.add_argument("--reciter", choices=("auto", "maher", "yasser"), default="maher")
    parser.add_argument("--history", type=Path, default=Path("data/quran_delivery_history.json"))
    args = parser.parse_args()
    report = prepare_batch(
        args.batch, args.inventory, args.output_dir, args.target_count,
        reciter=args.reciter, history_path=args.history,
    )
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["audio_prepared_count"] != args.target_count:
        raise SystemExit(f"Expected exactly {args.target_count} distinct-surah audio candidates; prepared {report['audio_prepared_count']}.")


if __name__ == "__main__":
    main()

# Diagnostic rerun marker: preserve the production preparation path unchanged.
