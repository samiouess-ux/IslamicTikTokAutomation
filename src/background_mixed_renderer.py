"""Render mixed approved photo/video background reels for Quran scenes.

This module keeps media-specific preparation separate, then crossfades the
normalized scene clips into one 9:16 reel. It does not publish or send media.
"""
from __future__ import annotations

import hashlib
import math
import subprocess
import urllib.request
from pathlib import Path

from PIL import Image



# Conservative visual associations: only use subjects already represented in
# the approved library. Abstract Quran themes without a suitable asset fall
# back to the approved, calm visual rotation rather than literal depictions.
_SCENE_KEYWORDS = {
    "sea": ("البحر", "بحر", "موج", "بحارا", "البحار", "sea", "ocean", "waves"),
    "mountains": ("الجبال", "جبل", "رواسي", "mountain", "mountains"),
    "desert": ("الصحراء", "رمال", "desert", "sand"),
    "sky": ("السماء", "السماوات", "نجوم", "قمر", "الشمس", "سماء", "sky", "stars", "sun", "moon"),
    "nature": ("جنة", "جنات", "شجر", "أشجار", "زرع", "نبات", "الأرض", "حدائق", "garden", "trees", "nature"),
    "mosque": ("مسجد", "المساجد", "المسجد", "المحراب", "المآذن", "mosque", "islamic"),
}


def _scene_tags(scene: dict) -> set[str]:
    text = " ".join(
        str(value)
        for verse in scene.get("verses", [])
        for value in (verse.get("arabic", ""), verse.get("english", ""))
    ).lower()
    return {tag for tag, words in _SCENE_KEYWORDS.items() if any(word in text for word in words)}


def _asset_tags(asset: dict) -> set[str]:
    raw = {str(asset.get("category", "")).lower()}
    raw.update(str(tag).lower() for tag in asset.get("tags", []))
    description = str(asset.get("description", "")).lower()
    tags = set(raw)
    aliases = {
        "sea": {"sea", "ocean", "water", "river"},
        "mountains": {"mountains", "mountain"},
        "desert": {"desert"},
        "sky": {"sky", "sunset"},
        "nature": {"nature", "forest", "garden", "trees"},
        "mosque": {"mosque", "mosque_interior", "historic_mosque", "islamic_architecture", "architecture"},
    }
    for tag, values in aliases.items():
        if tags.intersection(values) or any(value in description for value in values):
            tags.add(tag)
    return tags


def group_scenes_evenly(
    scenes: list[dict], duration: float, minimum: int = 4, maximum: int = 5,
) -> list[dict]:
    """Split the full timeline into 4–5 balanced background intervals.

    Background intervals are independent of ayah overlay timing. A long ayah
    may therefore span multiple background intervals without changing when
    its Quran text or audio appears.
    """
    if not scenes:
        raise ValueError("No timed ayah scenes were supplied for background grouping.")
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Background grouping duration must be finite and positive.")
    if minimum < 1 or maximum < minimum:
        raise ValueError("Invalid background scene count bounds.")

    durations = [float(scene["duration"]) for scene in scenes]
    if any(not math.isfinite(value) or value <= 0 for value in durations):
        raise ValueError("Every ayah scene must have a finite positive duration.")
    durations[-1] += duration - sum(durations)
    if durations[-1] <= 0:
        raise ValueError("Ayah scene timings exceed the audio duration.")

    count = min(maximum, max(minimum, len(scenes)))
    target = duration / count
    scene_ranges = []
    cursor = 0.0
    for scene, scene_duration in zip(scenes, durations):
        scene_start = cursor
        cursor += scene_duration
        scene_ranges.append((scene_start, cursor, scene.get("verses", [])))

    groups: list[dict] = []
    for index in range(count):
        interval_start = index * target
        interval_end = duration if index == count - 1 else (index + 1) * target
        overlapping_verses = []
        for scene_start, scene_end, verses in scene_ranges:
            if scene_start < interval_end and scene_end > interval_start:
                overlapping_verses.extend(verses)
        if not overlapping_verses:
            raise ValueError("Balanced background interval does not overlap an ayah scene.")
        groups.append({
            "verses": overlapping_verses,
            "duration": interval_end - interval_start,
        })

    if abs(sum(group["duration"] for group in groups) - duration) > 1e-6:
        raise ValueError("Balanced background intervals do not cover the audio duration.")
    return groups

def select_scene_backgrounds(
    assets: list[dict], scene_count: int, rotation_key: str,
    recent_ids: list[str] | tuple[str, ...] = (),
    scenes: list[dict] | None = None,
) -> list[dict]:
    """Deterministically rotate approved assets, preferring media-type variety."""
    if scene_count < 1:
        raise ValueError("At least one scene is required.")
    if not rotation_key.strip():
        raise ValueError("A non-empty background rotation key is required.")
    if not assets:
        raise ValueError("No approved mixed background assets are available.")
    ids = [item.get("asset_id") for item in assets]
    if any(not value for value in ids) or len(ids) != len(set(ids)):
        raise ValueError("Mixed background asset IDs must be present and unique.")

    recent = set(recent_ids)
    unused = [item for item in assets if item["asset_id"] not in recent]
    if not unused:
        unused = list(assets)
    selected: list[dict] = []
    pool = list(unused)
    previous_type = None
    for index in range(scene_count):
        available = [item for item in pool if item["media_type"] != previous_type]
        if not available:
            available = pool
        wanted = _scene_tags(scenes[index]) if scenes and index < len(scenes) else set()
        if wanted:
            matched = [item for item in available if wanted.intersection(_asset_tags(item))]
            if matched:
                available = matched
        if not available:
            pool = list(assets)
            available = [item for item in pool if item["media_type"] != previous_type] or pool

        def score(item: dict) -> str:
            return hashlib.sha256(
                f"{rotation_key}:{index}:{item['asset_id']}".encode("utf-8")
            ).hexdigest()

        chosen = min(available, key=score)
        selected.append(chosen)
        previous_type = chosen["media_type"]
        pool = [item for item in pool if item["asset_id"] != chosen["asset_id"]]
    return selected


def _run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def _probe(path: Path) -> tuple[float, int, int]:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration",
        "-of", "default=noprint_wrappers=1", str(path)
    ], text=True)
    values = {}
    for line in raw.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    duration = float(values["duration"])
    width, height = int(values["width"]), int(values["height"])
    if not math.isfinite(duration) or duration <= 0 or width <= 0 or height <= 0:
        raise ValueError(f"Invalid background media metadata: {path}")
    return duration, width, height


def _download(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "IslamicTikTokAutomation/1.0"}
    )
    with urllib.request.urlopen(request, timeout=90) as response, destination.open("wb") as out:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
    if destination.stat().st_size < 50_000:
        raise ValueError(f"Downloaded background is unexpectedly small: {destination}")


def build_mixed_background_reel(
    assets: list[dict], scenes: list[dict], duration: float, work: Path,
    destination: Path, rotation_key: str, recent_ids: list[str] | tuple[str, ...] = (),
) -> list[str]:
    """Prepare each chosen photo/video scene independently and crossfade them."""
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Mixed background duration must be finite and positive.")
    if not scenes:
        raise ValueError("No timed scenes were supplied for mixed backgrounds.")
    if not rotation_key.strip():
        raise ValueError("A non-empty mixed background rotation key is required.")

    chosen = select_scene_backgrounds(assets, len(scenes), rotation_key, recent_ids, scenes)
    scene_durations = [float(scene["duration"]) for scene in scenes]
    if any(not math.isfinite(value) or value <= 0 for value in scene_durations):
        raise ValueError("Every mixed background scene must have a finite positive duration.")
    scene_durations[-1] += duration - sum(scene_durations)
    if scene_durations[-1] <= 0:
        raise ValueError("Timed background scenes exceed the audio duration.")

    work.mkdir(parents=True, exist_ok=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    transition = min(0.6, min(scene_durations) * 0.20) if len(chosen) > 1 else 0.0
    segments: list[Path] = []

    for index, (asset, scene_duration) in enumerate(zip(chosen, scene_durations)):
        clip_duration = scene_duration + (transition if index < len(chosen) - 1 else 0.0)
        segment = work / f"mixed_background_scene_{index}.mp4"
        if asset["media_type"] == "photo":
            source = Path(asset["asset_path"])
            if not source.is_file() or source.stat().st_size < 50_000:
                raise ValueError(f"Approved photo is missing or too small: {asset['asset_id']}")
            with Image.open(source) as image:
                image.verify()
            with Image.open(source) as image:
                if image.width < 720 or image.height < 720:
                    raise ValueError(f"Approved photo dimensions are too small: {asset['asset_id']}")
            _run([
                "ffmpeg", "-hide_banner", "-y", "-loop", "1", "-framerate", "30",
                "-t", f"{clip_duration:.6f}", "-i", str(source),
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,"
                       "crop=1080:1920,setsar=1,zoompan="
                       "z='min(1+0.00012*on,1.035)':"
                       "x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':"
                       "d=1:s=1080x1920:fps=30,format=yuv420p",
                "-an", "-t", f"{clip_duration:.6f}", "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-r", "30", str(segment)
            ])
        elif asset["media_type"] == "video":
            url = asset.get("asset_url")
            if not isinstance(url, str) or not url.startswith("https://"):
                raise ValueError(f"Approved video has no verified HTTPS source: {asset['asset_id']}")
            raw = work / f"mixed_background_source_{index}.mp4"
            _download(url, raw)
            _, width, height = _probe(raw)
            if height <= width or width / height > 0.70:
                raise ValueError(f"Video is not portrait 9:16 media: {asset['asset_id']}")
            _run([
                "ffmpeg", "-hide_banner", "-y", "-stream_loop", "-1", "-i", str(raw),
                "-t", f"{clip_duration:.6f}",
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,"
                       "crop=1080:1920,setsar=1,fps=30,format=yuv420p",
                "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                "-pix_fmt", "yuv420p", "-r", "30", str(segment)
            ])
        else:
            raise ValueError(f"Unsupported background media type: {asset.get('media_type')}")

        _, width, height = _probe(segment)
        if (width, height) != (1080, 1920):
            raise ValueError(f"Normalized background segment is not 1080x1920: {segment}")
        segments.append(segment)

    inputs: list[str] = []
    filters: list[str] = []
    for index, segment in enumerate(segments):
        inputs += ["-i", str(segment)]
        filters.append(f"[{index}:v]setpts=PTS-STARTPTS,format=yuv420p[s{index}]")

    current = "s0"
    elapsed = scene_durations[0]
    for index in range(1, len(segments)):
        label = f"x{index}"
        filters.append(
            f"[{current}][s{index}]xfade=transition=fade:duration={transition:.6f}:"
            f"offset={elapsed:.6f}[{label}]"
        )
        current = label
        elapsed += scene_durations[index]

    filters.append(
        f"[{current}]trim=duration={duration:.6f},setpts=PTS-STARTPTS,"
        "fps=30,format=yuv420p[outv]"
    )
    _run([
        "ffmpeg", "-hide_banner", "-y", *inputs, "-filter_complex", ";".join(filters),
        "-map", "[outv]", "-an", "-t", f"{duration:.6f}", "-c:v", "libx264",
        "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
        str(destination)
    ])
    actual, width, height = _probe(destination)
    if (width, height) != (1080, 1920) or actual + 0.10 < duration:
        raise ValueError(
            f"Mixed background reel failed output validation: {width}x{height}, "
            f"{actual:.3f}s for {duration:.3f}s."
        )
    ids = [item["asset_id"] for item in chosen]
    types = [item["media_type"] for item in chosen]
    print("Mixed photo/video background sequence:", list(zip(types, ids)))
    return ids
