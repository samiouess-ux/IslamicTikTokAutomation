"""Render mixed approved photo/video background reels for Quran scenes.

This module keeps media-specific preparation separate, then crossfades the
normalized scene clips into one 9:16 reel. It does not publish or send media.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import urllib.request
from pathlib import Path

from PIL import Image


_ARABIC_DIACRITICS = re.compile(r"[\u0640\u064B-\u065F\u0670\u06D6-\u06ED]")
_SCENE_TERMS = {
    "water": ("ماء", "الماء", "بحر", "البحر", "أنهار", "نهر", "مطر", "المطر",
              "water", "sea", "ocean", "river", "rain", "waterfall", "springs"),
    "mountains": ("جبل", "الجبال", "رواسي", "طور", "mountain", "mountains", "peaks"),
    "forest": ("شجر", "أشجار", "غابات", "نبات", "زرع", "trees", "forest", "woods", "vegetation"),
    "nature": ("أرض", "الأرض", "خلق", "خلقنا", "جنة", "جنات", "حدائق",
               "earth", "creation", "garden", "gardens", "meadow", "nature"),
    "sky": ("سماء", "السماوات", "نجوم", "قمر", "الشمس", "فلك",
            "heaven", "heavens", "sky", "stars", "moon", "sun", "clouds", "cloud"),
    "desert": ("رمال", "صحراء", "الصحراء", "desert", "sand", "dunes"),
    "night": ("ليل", "الليل", "ظلمات", "ليلًا", "night", "darkness", "dawn"),
    "architecture": ("مسجد", "المساجد", "الصلاة", "المحراب", "mosque", "prayer", "worship"),
    # Abstract meanings are mapped to broad visual moods, never literal depictions of the unseen.
    "calm": ("رحمة", "الرحمن", "رحيم", "سكينة", "طمأنينة", "سلام", "مغفرة", "عفو",
             "mercy", "peace", "calm", "tranquil", "forgiveness", "comfort", "rest"),
    "hopeful": ("نور", "النور", "يهدي", "هداية", "بشرى", "يسر", "يسرا", "اليسر", "العسر",
                "light", "guidance", "guide", "hope", "sunrise", "glad tidings", "ease",
                "relief", "after hardship"),
    "solemn": ("القيامة", "الساعة", "الحساب", "العذاب", "النار", "يوم الدين",
               "resurrection", "judgment", "judgement", "account", "punishment", "fire"),
    "gratitude": ("نعمة", "رزق", "شكر", "أنعم", "blessing", "provision", "gratitude", "bounty"),
}
_TAG_WEIGHTS = {
    "water": 4, "mountains": 4, "desert": 3, "forest": 3,
    "sky": 3, "night": 2, "architecture": 3, "nature": 2,
    "calm": 3, "hopeful": 3, "solemn": 3, "gratitude": 2,
}


def _normalize_scene_text(value: str) -> str:
    normalized = _ARABIC_DIACRITICS.sub("", value).lower()
    # Normalize common Uthmani/Arabic alef forms so Quran text is matched
    # without changing the source text used for display or recitation.
    return normalized.translate(str.maketrans({
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي",
    }))


def infer_scene_background_tags(scene: dict) -> set[str]:
    """Infer broad visual themes from exact Arabic and Saheeh English scene text."""
    verses = scene.get("verses", [])
    parts = []
    for verse in verses if isinstance(verses, list) else []:
        if isinstance(verse, dict):
            parts.extend((str(verse.get("arabic", "")), str(verse.get("english", ""))))
    text = _normalize_scene_text(" ".join(parts))
    found = set()
    for tag, terms in _SCENE_TERMS.items():
        for term in terms:
            normalized_term = _normalize_scene_text(term)
            if re.fullmatch(r"[a-z ]+", normalized_term):
                if re.search(r"(?<![a-z])" + re.escape(normalized_term) + r"(?![a-z])", text):
                    found.add(tag)
                    break
            elif normalized_term and normalized_term in text:
                found.add(tag)
                break
    return found


def _asset_background_tags(asset: dict) -> set[str]:
    """Normalize catalog tags, category and description into comparable themes."""
    raw = " ".join(str(value) for value in (
        asset.get("category", ""), asset.get("description", ""),
        *(asset.get("tags", []) if isinstance(asset.get("tags", []), list) else []),
    )).lower().replace("_", " ").replace("-", " ")
    tags = set()
    aliases = {
        "water": ("water", "sea", "ocean", "river", "waterfall", "lake", "shore"),
        "mountains": ("mountain", "mountains", "peak", "hill", "cliff"),
        "forest": ("forest", "tree", "trees", "wood", "lush", "greenery"),
        "nature": ("nature", "meadow", "field", "garden", "landscape", "rural", "grass"),
        "sky": ("sky", "cloud", "sunset", "sunrise", "stars", "moon", "night", "dawn", "dusk", "twilight", "fog", "mist"),
        "desert": ("desert", "sand", "dune"),
        "night": ("night", "dark", "lantern"),
        "architecture": ("mosque", "architecture", "arabesque", "islamic art", "courtyard", "minaret", "kaaba", "mecca"),
        "calm": ("serene", "peaceful", "quiet", "calm", "gentle", "soft", "tranquil"),
        "hopeful": ("sunrise", "dawn", "golden", "light", "glow", "illuminated", "sunset"),
        "solemn": ("dramatic", "storm", "winter", "dark", "night", "rugged"),
        "gratitude": ("garden", "greenery", "lush", "bounty", "harvest", "fruit"),
    }
    for tag, words in aliases.items():
        if any(
            re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", raw)
            for word in words
        ):
            tags.add(tag)
    return tags


def select_scene_backgrounds(
    assets: list[dict], scene_count: int, rotation_key: str,
    recent_ids: list[str] | tuple[str, ...] = (),
    scenes: list[dict] | None = None,
) -> list[dict]:
    """Select varied approved assets using scene meaning, recency and media diversity."""
    if scene_count < 1:
        raise ValueError("At least one scene is required.")
    if not rotation_key.strip():
        raise ValueError("A non-empty background rotation key is required.")
    if not assets:
        raise ValueError("No approved mixed background assets are available.")
    ids = [item.get("asset_id") for item in assets]
    if any(not value for value in ids) or len(ids) != len(set(ids)):
        raise ValueError("Mixed background asset IDs must be present and unique.")
    if scenes is not None and len(scenes) != scene_count:
        raise ValueError("Scene metadata count must match scene_count.")

    recent = set(recent_ids)
    fresh = [item for item in assets if item["asset_id"] not in recent]
    base_pool = fresh or list(assets)
    selected: list[dict] = []
    used_ids: set[str] = set()
    previous_type = None

    for index in range(scene_count):
        if len(used_ids) == len(base_pool):
            used_ids.clear()
        available = [item for item in base_pool if item["asset_id"] not in used_ids]
        if not available:
            available = [item for item in assets if item["asset_id"] not in used_ids]
        scene_tags = infer_scene_background_tags(scenes[index]) if scenes else set()

        def score(item: dict) -> tuple[int, int, int, str]:
            asset_tags = _asset_background_tags(item)
            matched = scene_tags.intersection(asset_tags)
            semantic_match = 1 if matched else 0
            if matched:
                relevance = sum(_TAG_WEIGHTS[tag] for tag in matched)
            else:
                # If no approved asset actually matches the verse themes, fall back
                # to calm, natural scenery rather than treating any random asset as
                # a semantic match.
                relevance = sum(_TAG_WEIGHTS[tag] for tag in asset_tags.intersection(
                    {"nature", "water", "mountains", "forest", "sky", "desert"}
                ))
            alternation = 1 if previous_type and item["media_type"] != previous_type else 0
            digest = hashlib.sha256(
                f"{rotation_key}:{index}:{item['asset_id']}".encode("utf-8")
            ).hexdigest()
            return semantic_match, relevance, alternation, digest

        # Semantic relevance wins; media alternation and deterministic rotation break ties.
        chosen = max(available, key=score)
        selected.append(chosen)
        used_ids.add(chosen["asset_id"])
        previous_type = chosen["media_type"]
    return selected



def group_background_scenes(scenes: list[dict], max_groups: int = 3) -> list[dict]:
    """Coalesce adjacent verse scenes into at most three meaning-aware background shots.

    Text overlays and audio timing remain verse-by-verse in the caller. Only the
    background reel uses these merged groups, reducing distracting visual cuts.
    """
    if max_groups < 1:
        raise ValueError("At least one background group is required.")
    if not scenes:
        raise ValueError("No timed scenes were supplied for background grouping.")

    groups = [
        {
            "verses": list(scene.get("verses", [])),
            "duration": float(scene["duration"]),
        }
        for scene in scenes
    ]
    if any(not math.isfinite(group["duration"]) or group["duration"] <= 0 for group in groups):
        raise ValueError("Every background scene must have a finite positive duration.")

    while len(groups) > max_groups:
        tags = [infer_scene_background_tags(group) for group in groups]
        # Preserve verse order. Prefer merging adjacent scenes with shared meaning;
        # when no themes overlap, merge the shortest neighboring duration pair.
        merge_index = min(
            range(len(groups) - 1),
            key=lambda index: (
                -len(tags[index].intersection(tags[index + 1])),
                groups[index]["duration"] + groups[index + 1]["duration"],
                index,
            ),
        )
        left, right = groups[merge_index], groups[merge_index + 1]
        groups[merge_index:merge_index + 2] = [{
            "verses": [*left["verses"], *right["verses"]],
            "duration": left["duration"] + right["duration"],
        }]

    return groups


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

    background_scenes = group_background_scenes(scenes, max_groups=3)
    chosen = select_scene_backgrounds(
        assets, len(background_scenes), rotation_key, recent_ids, background_scenes
    )
    scene_durations = [float(scene["duration"]) for scene in background_scenes]
    if any(not math.isfinite(value) or value <= 0 for value in scene_durations):
        raise ValueError("Every mixed background scene must have a finite positive duration.")
    scene_durations[-1] += duration - sum(scene_durations)
    if scene_durations[-1] <= 0:
        raise ValueError("Timed background scenes exceed the audio duration.")

    work.mkdir(parents=True, exist_ok=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    match_report = []
    for index, (scene, asset) in enumerate(zip(background_scenes, chosen), start=1):
        scene_tags = infer_scene_background_tags(scene)
        asset_tags = _asset_background_tags(asset)
        matched = sorted(scene_tags.intersection(asset_tags))
        record = {
            "scene": index,
            "verses": [
                int(verse.get("number", 0)) for verse in scene.get("verses", [])
                if isinstance(verse, dict)
            ],
            "scene_themes": sorted(scene_tags),
            "selection_mode": "meaning_match" if matched else "natural_fallback",
            "asset_id": asset["asset_id"],
            "media_type": asset["media_type"],
            "asset_themes": sorted(asset_tags),
            "matched_themes": matched,
        }
        match_report.append(record)
        print(
            f"Background scene {index}: mode={record['selection_mode']} "
            f"themes={record['scene_themes']} asset={record['asset_id']} "
            f"matched={matched}"
        )
    (work / "background_match_report.json").write_text(
        json.dumps(match_report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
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
                       "d=1:s=1080x1920:fps=30,eq=contrast=1.03:saturation=1.06:brightness=0.01,format=yuv420p",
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
                       "crop=1080:1920,setsar=1,fps=30,eq=contrast=1.03:saturation=1.06:brightness=0.01,format=yuv420p",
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
