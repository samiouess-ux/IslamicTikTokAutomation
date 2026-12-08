"""Render strictly review-only Quran previews from selected whole-ayah audio.

Uses the curated, user-approved Pexels moving-background rotation, exact catalog
text, and original processed MP3 ayah streams. It never approves or publishes.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import subprocess
import tempfile
import unicodedata
import zipfile
from datetime import datetime, timezone
import urllib.request
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter, ImageOps, features
from quran_visual_history import load_history as load_visual_history, recent_usage as recent_visual_usage
from build_yasser_short_surah_replay import (
    REPLAY_MODE, REPLAY_ALLOWLIST_VERSION, YASSER_SHORT_SURAH_REPLAY_ALLOWLIST,
)

SURAH_NAMES = [
    "الفاتحة",
    "البقرة",
    "آل عمران",
    "النساء",
    "المائدة",
    "الأنعام",
    "الأعراف",
    "الأنفال",
    "التوبة",
    "يونس",
    "هود",
    "يوسف",
    "الرعد",
    "إبراهيم",
    "الحجر",
    "النحل",
    "الإسراء",
    "الكهف",
    "مريم",
    "طه",
    "الأنبياء",
    "الحج",
    "المؤمنون",
    "النور",
    "الفرقان",
    "الشعراء",
    "النمل",
    "القصص",
    "العنكبوت",
    "الروم",
    "لقمان",
    "السجدة",
    "الأحزاب",
    "سبأ",
    "فاطر",
    "يس",
    "الصافات",
    "ص",
    "الزمر",
    "غافر",
    "فصلت",
    "الشورى",
    "الزخرف",
    "الدخان",
    "الجاثية",
    "الأحقاف",
    "محمد",
    "الفتح",
    "الحجرات",
    "ق",
    "الذاريات",
    "الطور",
    "النجم",
    "القمر",
    "الرحمن",
    "الواقعة",
    "الحديد",
    "المجادلة",
    "الحشر",
    "الممتحنة",
    "الصف",
    "الجمعة",
    "المنافقون",
    "التغابن",
    "الطلاق",
    "التحريم",
    "الملك",
    "القلم",
    "الحاقة",
    "المعارج",
    "نوح",
    "الجن",
    "المزمل",
    "المدثر",
    "القيامة",
    "الإنسان",
    "المرسلات",
    "النبأ",
    "النازعات",
    "عبس",
    "التكوير",
    "الانفطار",
    "المطففين",
    "الانشقاق",
    "البروج",
    "الطارق",
    "الأعلى",
    "الغاشية",
    "الفجر",
    "البلد",
    "الشمس",
    "الليل",
    "الضحى",
    "الشرح",
    "التين",
    "العلق",
    "القدر",
    "البينة",
    "الزلزلة",
    "العاديات",
    "القارعة",
    "التكاثر",
    "العصر",
    "الهمزة",
    "الفيل",
    "قريش",
    "الماعون",
    "الكوثر",
    "الكافرون",
    "النصر",
    "المسد",
    "الإخلاص",
    "الفلق",
    "الناس"
]

# Fully vocalized chapter names for the opening cover (Amiri Bold / RAQM).
SURAH_NAMES_TASHKEEL = [
    "الْفَاتِحَةِ", "الْبَقَرَةِ", "آلِ عِمْرَانَ", "النِّسَاءِ",
    "الْمَائِدَةِ", "الْأَنْعَامِ", "الْأَعْرَافِ", "الْأَنْفَالِ",
    "التَّوْبَةِ", "يُونُسَ", "هُودٍ", "يُوسُفَ", "الرَّعْدِ",
    "إِبْرَاهِيمَ", "الْحِجْرِ", "النَّحْلِ", "الْإِسْرَاءِ",
    "الْكَهْفِ", "مَرْيَمَ", "طٰهٰ", "الْأَنْبِيَاءِ", "الْحَجِّ",
    "الْمُؤْمِنُونَ", "النُّورِ", "الْفُرْقَانِ", "الشُّعَرَاءِ",
    "النَّمْلِ", "الْقَصَصِ", "الْعَنْكَبُوتِ", "الرُّومِ",
    "لُقْمَانَ", "السَّجْدَةِ", "الْأَحْزَابِ", "سَبَأَ",
    "فَاطِرٍ", "يسٓ", "الصَّافَّاتِ", "صٓ", "الزُّمَرِ",
    "غَافِرٍ", "فُصِّلَتْ", "الشُّورَىٰ", "الزُّخْرُفِ",
    "الدُّخَانِ", "الْجَاثِيَةِ", "الْأَحْقَافِ", "مُحَمَّدٍ",
    "الْفَتْحِ", "الْحُجُرَاتِ", "قٓ", "الذَّارِيَاتِ",
    "الطُّورِ", "النَّجْمِ", "الْقَمَرِ", "الرَّحْمَٰنِ",
    "الْوَاقِعَةِ", "الْحَدِيدِ", "الْمُجَادِلَةِ", "الْحَشْرِ",
    "الْمُمْتَحَنَةِ", "الصَّفِّ", "الْجُمُعَةِ", "الْمُنَافِقُونَ",
    "التَّغَابُنِ", "الطَّلَاقِ", "التَّحْرِيمِ", "الْمُلْكِ",
    "الْقَلَمِ", "الْحَاقَّةِ", "الْمَعَارِجِ", "نُوحٍ",
    "الْجِنِّ", "الْمُزَّمِّلِ", "الْمُدَّثِّرِ", "الْقِيَامَةِ",
    "الْإِنْسَانِ", "الْمُرْسَلَاتِ", "النَّبَإِ", "النَّازِعَاتِ",
    "عَبَسَ", "التَّكْوِيرِ", "الْإِنْفِطَارِ", "الْمُطَفِّفِينَ",
    "الْإِنْشِقَاقِ", "الْبُرُوجِ", "الطَّارِقِ", "الْأَعْلَىٰ",
    "الْغَاشِيَةِ", "الْفَجْرِ", "الْبَلَدِ", "الشَّمْسِ",
    "اللَّيْلِ", "الضُّحَىٰ", "الشَّرْحِ", "التِّينِ",
    "الْعَلَقِ", "الْقَدْرِ", "الْبَيِّنَةِ", "الزَّلْزَلَةِ",
    "الْعَادِيَاتِ", "الْقَارِعَةِ", "التَّكَاثُرِ", "الْعَصْرِ",
    "الْهُمَزَةِ", "الْفِيلِ", "قُرَيْشٍ", "الْمَاعُونِ",
    "الْكَوْثَرِ", "الْكَافِرُونَ", "النَّصْرِ", "الْمَسَدِ",
    "الْإِخْلَاصِ", "الْفَلَقِ", "النَّاسِ",
]
COVER_TEMPLATE_IDS = ("open_gold_brackets",)
COVER_TEMPLATE_ARCHIVE = Path("assets/background_photos/quran_cover_templates.zip")

BACKGROUND_CATALOG = Path("data/background_candidates.json")
BACKGROUND_PHOTO_MANIFEST = Path("data/background_photos_manifest.json")

INTRO_DURATION_SECONDS = 1.2
INTRO_FADE_SECONDS = 0.8

PALETTES = [
    ((12, 31, 46), (25, 68, 75), (220, 190, 125)),
    ((31, 24, 48), (67, 47, 82), (226, 203, 151)),
    ((18, 42, 34), (40, 79, 57), (213, 221, 175)),
    ((36, 31, 25), (83, 63, 43), (230, 205, 155)),
]


def download_background(url: str, destination: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "IslamicTikTokAutomation/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response, destination.open("wb") as target:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            target.write(chunk)


def font_file() -> str:
    result = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Amiri:style=Bold"], text=True
    ).strip()
    if not result or not Path(result).is_file():
        raise RuntimeError("Amiri Bold font is required for Arabic preview rendering.")
    return result


def fit_translation_lines(draw: ImageDraw.ImageDraw, text: str, font_path: str,
                          max_width: int = 820, max_lines: int = 8):
    """Fit the complete translation in the lower text area; never truncate it.

    Long English translations can wrap to more lines and use a smaller font.
    The eight-line fallback is vertically bounded around the translation area's
    center, leaving the ayah medallion and footer divider unobstructed.
    """
    last_line_count = 0
    for size in (32, 30, 28, 26, 24, 22, 20, 18, 16):
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size
        )
        lines, current = [], ""
        for word in text.split():
            if draw.textbbox((0, 0), word, font=font)[2] > max_width:
                raise ValueError("A translation word is wider than the available text area.")
            candidate = (current + " " + word).strip()
            if draw.textbbox((0, 0), candidate, font=font)[2] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        last_line_count = len(lines)
        if len(lines) <= max_lines:
            return font, lines, max(30, size + 12)
    raise ValueError(
        f"Translation needs {last_line_count} lines; it cannot fit safely "
        "inside the reserved area without clipping."
    )


def fit_arabic_lines(draw: ImageDraw.ImageDraw, text: str, font_path: str,
                     max_width: int = 850, max_lines: int = 7,
                     max_height: int = 390):
    """Fit the complete Uthmani ayah to a fixed-height area below the surah title.

    The font steps down progressively for long ayahs. Both line count and total
    block height are checked, so a wrapped ayah cannot grow upward into the
    title cartouche. No Quran words are removed or rewritten.
    """
    for size in (84, 80, 76, 72, 68, 64, 60, 56, 52, 48, 44, 40, 36, 32, 28):
        font = ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.RAQM)
        lines, current = [], ""
        for word in text.split():
            candidate = (current + " " + word).strip()
            bounds = draw.textbbox((0, 0), candidate, font=font,
                                   direction="rtl", language="ar")
            if bounds[2] - bounds[0] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                word_bounds = draw.textbbox((0, 0), word, font=font,
                                            direction="rtl", language="ar")
                if word_bounds[2] - word_bounds[0] > max_width:
                    raise ValueError("A Quran word is wider than the available text area.")
                current = word
        if current:
            lines.append(current)

        # Avoid leaving a standalone Arabic one-letter particle (for example
        # و / ف) on its own display line. Rebalance with an adjacent complete
        # word, preserving the exact source word order and spelling.
        orphan_unresolved = False
        line_index = 0
        while line_index < len(lines):
            line_words = lines[line_index].split()
            if len(line_words) != 1:
                line_index += 1
                continue
            orphan = line_words[0]
            arabic_letters = sum(
                1 for character in orphan
                if character.isalpha() and "ARABIC" in unicodedata.name(character, "")
            )
            if arabic_letters != 1:
                line_index += 1
                continue

            if line_index > 0:
                adjacent_words = lines[line_index - 1].split()
                if not adjacent_words:
                    line_index += 1
                    continue
                candidate = adjacent_words[-1] + " " + orphan
                replace_index = line_index - 1
                replacement_words = adjacent_words[:-1]
            elif line_index + 1 < len(lines):
                adjacent_words = lines[line_index + 1].split()
                if not adjacent_words:
                    line_index += 1
                    continue
                candidate = orphan + " " + adjacent_words[0]
                replace_index = line_index + 1
                replacement_words = adjacent_words[1:]
            else:
                line_index += 1
                continue

            candidate_bounds = draw.textbbox(
                (0, 0), candidate, font=font,
                direction="rtl", language="ar"
            )
            candidate_width = candidate_bounds[2] - candidate_bounds[0]
            if candidate_width > max_width:
                orphan_unresolved = True
                break

            lines[line_index] = candidate
            if replacement_words:
                lines[replace_index] = " ".join(replacement_words)
                line_index += 1
            else:
                lines.pop(replace_index)
                if replace_index < line_index:
                    line_index -= 1

        if orphan_unresolved:
            continue

        line_height = (max(48, int(size * 1.4)) if size <= 40
                       else max(72, int(size * 1.48)))
        block_height = max(0, len(lines) - 1) * line_height
        if len(lines) <= max_lines and block_height <= max_height:
            return font, lines, line_height
    raise ValueError(
        "Arabic ayah cannot fit safely below the surah title without clipping."
    )


def bold_font_file() -> str:
    result = subprocess.check_output(
        ["fc-match", "-f", "%{file}", "Amiri:style=Bold"], text=True
    ).strip()
    if not result or not Path(result).is_file():
        raise RuntimeError("Amiri Bold font is required for Quran title and verse numbers.")
    return result


APPROVED_DESIGN_REFERENCE = Path("references/approved_quran_design.png")
REFERENCE_AYAH_MEDALLION_BOX = (103, 860, 207, 968)


def _gold_reference_crop(reference: Image.Image, box: tuple[int, int, int, int],
                         *, clear_center: bool = False,
                         exclude_right_corner: bool = False) -> Image.Image:
    """Extract only saturated gold ornament pixels, not scenery or its glow."""
    crop = reference.crop(box).convert("RGB")
    # The approved title ornaments use a strict gold key to avoid scenery.
    # The medallion is different: its fine circular stroke contains pale,
    # antialiased highlights that the strict key fragmented into two arcs.
    # Use a softer gold key only for that tightly bounded medallion crop.
    gold = Image.new("L", crop.size, 0)
    if clear_center:
        gold.putdata([
            255 if (r > 105 and g > 58 and r > g * 0.88
                    and g > b * 1.015 and r - b > 12) else 0
            for r, g, b in crop.getdata()
        ])
    else:
        gold.putdata([
            255 if (r > 130 and g > 75 and r > g * 1.01
                    and g > b * 1.05 and r - b > 25) else 0
            for r, g, b in crop.getdata()
        ])
    # Remove isolated scenery specks, then soften the binary edge slightly so
    # the original antialiased gold linework composites naturally.
    # Keep fine ornamental curls and the thin medallion ring intact; a
    # median filter erases precisely these narrow strokes in the approved art.
    alpha = gold.filter(ImageFilter.GaussianBlur(0.35))
    # Preserve the complete right ornament, including its pointed upper finial.
    # The previous rectangular scenery mask cut through the finial and made
    # the bracket look shorter and misaligned. The gold color key already
    # separates the ornament from most of the surrounding scenery.
    if clear_center:
        left, top, right, bottom = box
        center_x, center_y = (left + right) // 2, (top + bottom) // 2
        mask = Image.new("L", crop.size, 255)
        mask_draw = ImageDraw.Draw(mask)
        # Clear the original numeral completely while preserving the medallion.
        # Clear only the old numeral's compact center area. The wider
        # previous mask erased the inner gold ring and left only broken arcs.
        mask_draw.ellipse((center_x - 22 - left, center_y - 22 - top,
                           center_x + 22 - left, center_y + 22 - top), fill=0)
        alpha = ImageChops.multiply(alpha, mask)
    result = crop.convert("RGBA")
    result.putalpha(alpha)
    return result


def draw_reference_surah_ornaments(image: Image.Image) -> None:
    """Composite the exact title brackets and divider pixels from the reference."""
    if not APPROVED_DESIGN_REFERENCE.is_file():
        raise FileNotFoundError(
            f"Approved Quran design reference is missing: {APPROVED_DESIGN_REFERENCE}"
        )
    with Image.open(APPROVED_DESIGN_REFERENCE) as source:
        reference = ImageOps.fit(
            source.convert("RGB"), (1080, 1920),
            method=Image.Resampling.LANCZOS
        )
    # Coordinates are on the 1080x1920 fitted reference itself.
    # The two title brackets are mirrored counterparts in the approved artwork.
    # Reuse the left bracket's original pixels, mirrored for the right side:
    # this preserves every fine gold stroke while avoiding the bright sunset
    # behind the right bracket being mistaken for ornament by the color key.
    left_box = (138, 448, 270, 665)
    left_ornament = _gold_reference_crop(reference, left_box)
    # Keep the exact approved gold linework, but reduce the brackets slightly
    # so the surah name reads first instead of being visually dominated by them.
    ornament_scale = 0.77
    ornament_size = (
        round(left_ornament.width * ornament_scale),
        round(left_ornament.height * ornament_scale),
    )
    left_ornament = left_ornament.resize(ornament_size, Image.Resampling.LANCZOS)
    left_position = (
        left_box[0] + (left_box[2] - left_box[0] - ornament_size[0]) // 2 + 10,
        left_box[1] + (left_box[3] - left_box[1] - ornament_size[1]) // 2,
    )
    image.alpha_composite(left_ornament, left_position)
    right_ornament = left_ornament.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    right_box = (810, 448, 942, 665)
    right_position = (
        right_box[0] + (right_box[2] - right_box[0] - ornament_size[0]) // 2 - 10,
        right_box[1] + (right_box[3] - right_box[1] - ornament_size[1]) // 2,
    )
    image.alpha_composite(right_ornament, right_position)
    divider_box = (298, 650, 784, 730)
    divider = _gold_reference_crop(reference, divider_box)
    divider_scale = 0.77
    divider_size = (
        round(divider.width * divider_scale),
        round(divider.height * divider_scale),
    )
    divider = divider.resize(divider_size, Image.Resampling.LANCZOS)
    divider_position = (
        divider_box[0] + (divider_box[2] - divider_box[0] - divider_size[0]) // 2,
        divider_box[1] + (divider_box[3] - divider_box[1] - divider_size[1]) // 2,
    )
    image.alpha_composite(divider, divider_position)


def draw_reference_ayah_medallion(image: Image.Image, ayah_number: int,
                                  font_path: str, center_y: int = 960) -> None:
    """Use the exact ornate medallion from the reference, with a dynamic number."""
    if not APPROVED_DESIGN_REFERENCE.is_file():
        raise FileNotFoundError(
            f"Approved Quran design reference is missing: {APPROVED_DESIGN_REFERENCE}"
        )
    with Image.open(APPROVED_DESIGN_REFERENCE) as source:
        reference = ImageOps.fit(
            source.convert("RGB"), (1080, 1920),
            method=Image.Resampling.LANCZOS
        )
    # The reference medallion is centered near y=914. The old crop began at
    # y=906 and removed its upper half, leaving only a lower crescent.
    box = REFERENCE_AYAH_MEDALLION_BOX
    medallion = _gold_reference_crop(reference, box, clear_center=True)
    destination_y = int(center_y) - (box[3] - box[1]) // 2
    image.alpha_composite(medallion, (box[0], destination_y))
    number_font = ImageFont.truetype(font_path, 32, layout_engine=ImageFont.Layout.RAQM)
    digits = str(ayah_number).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    draw = ImageDraw.Draw(image)
    draw.text((155, int(center_y)), digits, font=number_font, fill=(238, 184, 43, 255),
              anchor="mm", direction="rtl", language="ar",
              stroke_width=1, stroke_fill=(55, 34, 12, 170))


def fit_surah_title_font(draw: ImageDraw.ImageDraw, text: str, font_path: str,
                          center: tuple = (540, 520), max_width: int = 600,
                          max_height: int = 120):
    """Fit the complete surah title between the open ornamental brackets."""
    for size in (112, 104, 96, 88, 80, 72, 64):
        font = ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.RAQM)
        bounds = draw.textbbox(center, text, font=font, anchor="mm",
                               direction="rtl", language="ar")
        if bounds[2] - bounds[0] <= max_width and bounds[3] - bounds[1] <= max_height:
            return font
    raise ValueError("Surah title cannot fit safely between its ornamental brackets.")


def fit_surah_title(draw: ImageDraw.ImageDraw, surah_number: int,
                     font_path: str, center: tuple = (540, 520)):
    """Prefer a fully vocalized chapter name, but fall back when it will look cramped."""
    if not 1 <= surah_number <= len(SURAH_NAMES):
        raise ValueError(f"Invalid surah number: {surah_number}")
    for name in (SURAH_NAMES_TASHKEEL[surah_number - 1], SURAH_NAMES[surah_number - 1]):
        title = f"سورة {name}"
        try:
            font = fit_surah_title_font(draw, title, font_path, center=center)
            return title, font
        except ValueError:
            continue
    raise ValueError(f"Surah {surah_number} title cannot fit safely between its ornamental brackets.")


def plan_ayah_display_chunks(verse: dict, font_path: str,
                              audio_duration: float) -> list[dict]:
    """Split only visually dense ayahs into complete sequential display phrases.

    Arabic word order and spelling are preserved. Quran pause marks are preferred
    as visual break points. Audio timing is assigned later only by Quran-specific
    word alignment; if that fails, the renderer keeps the complete ayah visible.
    """
    arabic = verse.get("arabic_uthmani", verse.get("arabic", ""))
    english = verse.get("english_saheeh_international", verse.get("english", ""))
    if not isinstance(arabic, str) or not arabic.strip():
        raise ValueError("Cannot segment an empty Arabic ayah.")
    if not isinstance(english, str) or not english.strip():
        raise ValueError("Cannot segment an empty paired translation.")
    if not math.isfinite(audio_duration) or audio_duration <= 0 or not Path(font_path).is_file():
        return [{"arabic": arabic, "english": english}]

    probe_image = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    probe_draw = ImageDraw.Draw(probe_image)
    try:
        fitted_font, fitted_lines, _ = fit_arabic_lines(probe_draw, arabic, font_path)
    except ValueError:
        fitted_font, fitted_lines = None, []
    if fitted_font is not None and fitted_font.size >= 56 and len(fitted_lines) <= 4:
        return [{"arabic": arabic, "english": english}]

    # Keep the source's exact token spacing for lossless rejoining. A pause
    # sign that is its own token must travel with the preceding word's screen.
    pause_marks = ("ۚ", "ۖ", "ۗ", "ۘ", "ۙ", "ۛ", "ۜ")
    words = arabic.split()
    english_words = english.split()
    max_chunks = min(6, len(english_words), max(1, int(audio_duration / 1.5)))
    if len(words) < 2 or max_chunks < 2:
        return [{"arabic": arabic, "english": english}]

    target = max(1, math.ceil(len(words) / max_chunks))
    arabic_groups = []
    remaining = list(words)
    while remaining:
        if len(remaining) <= target + 2 or len(arabic_groups) >= max_chunks - 1:
            arabic_groups.append(remaining)
            break
        lower = max(1, target - 2)
        upper = min(len(remaining) - 1, target + 2)
        marked = [cut for cut in range(lower, upper + 1)
                  if any(mark in remaining[cut - 1] for mark in pause_marks)]
        cut = marked[-1] if marked else min(target, len(remaining) - 1)
        # Never start the next screen with a standalone waqf glyph.
        if (cut < len(remaining)
                and remaining[cut]
                and all(character in pause_marks for character in remaining[cut])):
            cut += 1
        arabic_groups.append(remaining[:cut])
        remaining = remaining[cut:]

    if len(arabic_groups) < 2:
        return [{"arabic": arabic, "english": english}]

    weights = [len(group) for group in arabic_groups]
    english_groups = []
    start = 0
    total_arabic_words = sum(weights)
    for group_index, weight in enumerate(weights):
        if group_index == len(weights) - 1:
            end = len(english_words)
        else:
            end = round(sum(weights[:group_index + 1]) / total_arabic_words
                        * len(english_words))
            end = max(start + 1, min(end, len(english_words)
                                     - (len(weights) - group_index - 1)))
        english_groups.append(english_words[start:end])
        start = end

    chunks = []
    for arabic_group, english_group in zip(arabic_groups, english_groups):
        chunks.append({
            "arabic": " ".join(arabic_group),
            "english": " ".join(english_group),
            "word_count": sum(1 for token in arabic_group
                              if any(character not in pause_marks for character in token)),
        })
    return chunks


def attach_waqf_marks_for_display(text: str) -> str:
    """Attach each Uthmani pause sign directly to its preceding display word.

    These pause signs are Unicode nonspacing marks. A zero-width joiner before
    them interrupts their association with the preceding Arabic base glyph and
    can make them render detached. Remove only the display-layer separator;
    preserve the original Quran source text and chunk manifests unchanged.
    """
    for pause_mark in ("ۚ", "ۖ", "ۗ", "ۘ", "ۙ", "ۛ", "ۜ"):
        text = text.replace(" " + pause_mark, pause_mark)
    return text


def make_frame(verse: dict, surah: int, index: int, out: Path,
               font_path: str, surah_name: str,
               include_surah_header: bool = True,
               arabic_display_text: str | None = None,
               english_display_text: str | None = None,
               show_ayah_number: bool = True) -> None:
    if not features.check("raqm"):
        raise RuntimeError("Pillow RAQM support is required; refusing unsafe Arabic shaping.")
    if not isinstance(verse.get("number"), int):
        raise ValueError("Every preview ayah needs an integer verse number.")

    # Approved reference: unobstructed full-bleed scenery, bright gold title
    # between open arabesque brackets, white Quran text, gold ayah medallion,
    # and centered English translation. No panel, border, or dark overlay.
    accent = (249, 232, 76)
    image = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    if include_surah_header:
        # Keep the approved header for standalone/reference frames. In rendered
        # videos the surah title appears only in the opening overlay, so it can
        # genuinely fade away instead of remaining underneath in the ayah layer.
        title_center = (540, 520)
        title_text, title_font = fit_surah_title(
            draw, surah, bold_font_file(), center=title_center
        )
        draw_reference_surah_ornaments(image)
        title_group = image.crop((0, 400, 1080, 760))
        image.paste((0, 0, 0, 0), (0, 400, 1080, 760))
        image.alpha_composite(title_group, (0, 360))
        draw.text(title_center, title_text, font=title_font, fill=(*accent, 255),
                  anchor="mm", direction="rtl", language="ar",
                  stroke_width=2, stroke_fill=(55, 34, 12, 190))
    
    arabic = arabic_display_text if arabic_display_text is not None else verse.get("arabic")
    english = english_display_text if english_display_text is not None else verse.get("english")
    # Keep source text lossless in manifests; normalize only its display layer.
    arabic = attach_waqf_marks_for_display(arabic)
    if (not isinstance(arabic, str) or not arabic.strip()
            or not isinstance(english, str) or not english.strip()):
        raise ValueError("Every preview ayah needs non-empty Arabic and paired translation.")

    body_font, lines, line_height = fit_arabic_lines(
        draw, arabic, font_path, max_width=620, max_lines=7, max_height=390
    )
    block_height = (len(lines) - 1) * line_height
    # Center the full Arabic ayah in its own zone below the surah heading.
    ayah_center_y = 1060
    start_y = ayah_center_y - block_height / 2
    for line_index, line in enumerate(lines):
        draw.text((540, start_y + line_index * line_height), line,
                  font=body_font, fill=(255, 255, 250, 255), anchor="mm",
                  direction="rtl", language="ar",
                  stroke_width=2, stroke_fill=(0, 0, 0, 150))

    # A long ayah may occupy several display screens: show its gold number
    # only on the first screen, never imply that later chunks are new ayahs.
    if show_ayah_number:
        draw_reference_ayah_medallion(
            image, verse["number"], bold_font_file(), center_y=ayah_center_y
        )

    english_font, en_lines, english_line_height = fit_translation_lines(
        draw, english, font_path, max_width=680, max_lines=8
    )
    english_block_height = (len(en_lines) - 1) * english_line_height
    # Include glyph descent in the Arabic bounds and preserve a visible gap.
    arabic_bottom = start_y + block_height + int(body_font.size * 0.65)
    english_start_y = arabic_bottom + 92
    english_bottom = english_start_y + english_block_height + int(english_font.size * 0.65)
    if english_bottom > 1780:
        raise ValueError(
            "Arabic ayah and complete English translation cannot fit without overlap; "
            "refusing to render a clipped preview."
        )
    for line_index, line in enumerate(en_lines):
        draw.text((540, english_start_y + line_index * english_line_height),
                  line, font=english_font, fill=(255, 255, 245, 255),
                  anchor="mm", stroke_width=2,
                  stroke_fill=(0, 0, 0, 155))
    image.save(out)


def load_cover_template(template_index: int) -> tuple[str, Image.Image]:
    """Load one exact user-supplied cover panel from the checked-in ZIP archive."""
    if not 0 <= template_index < len(COVER_TEMPLATE_IDS):
        raise ValueError(f"Invalid cover template index: {template_index}")
    if not COVER_TEMPLATE_ARCHIVE.is_file():
        raise FileNotFoundError(
            f"User-approved four-cover archive is missing: {COVER_TEMPLATE_ARCHIVE}"
        )
    template_id = COVER_TEMPLATE_IDS[template_index]
    archive_name = f"cover_{template_id}.jpg"
    try:
        with zipfile.ZipFile(COVER_TEMPLATE_ARCHIVE) as archive:
            raw = archive.read(archive_name)
        with Image.open(io.BytesIO(raw)) as source:
            return template_id, source.convert("RGBA").copy()
    except KeyError as exc:
        raise ValueError(f"Cover template {archive_name} is missing from {COVER_TEMPLATE_ARCHIVE}") from exc
    except Exception as exc:
        raise ValueError(f"Cover template {template_id} is not a valid image: {exc}") from exc


def fit_cover_title_font(draw: ImageDraw.ImageDraw, text: str, font_path: str,
                         center: tuple = (540, 780), max_width: int = 760,
                         max_height: int = 160):
    """Fit a fully vocalized Arabic surah title inside the original circular frame."""
    for size in (118, 110, 102, 94, 86, 78, 70):
        font = ImageFont.truetype(font_path, size, layout_engine=ImageFont.Layout.RAQM)
        bounds = draw.textbbox(center, text, font=font, anchor="mm",
                               direction="rtl", language="ar")
        if bounds[2] - bounds[0] <= max_width and bounds[3] - bounds[1] <= max_height:
            return font
    raise ValueError("Fully vocalized surah title cannot fit inside the original cover frame.")


def make_intro_frame(surah_number: int, start_ayah: int, end_ayah: int,
                     out: Path, font_path: str, surah_name: str,
                     background_frame: Path | None = None,
                     cover_rotation_index: int = 0) -> str:
    """Render the approved open-bracket title over the same first scene."""
    if not features.check("raqm"):
        raise RuntimeError("Pillow RAQM support is required; refusing unsafe Arabic shaping.")
    if not 1 <= surah_number <= len(SURAH_NAMES):
        raise ValueError(f"Invalid surah number: {surah_number}")
    if start_ayah < 1 or end_ayah < start_ayah:
        raise ValueError("Opening cover needs a valid, ordered ayah range.")
    # The opening layer is transparent and is composited over the live first
    # ayah scene by FFmpeg. A separate still background frame is unnecessary.
    # Keep background_frame in the signature for compatibility with callers.

    # This is a transparent title/range layer, not a full-screen cover.
    # The first ayah frame remains visible underneath from the very first frame.
    image = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    accent = (249, 232, 76)
    title_center = (540, 520)
    title_text, title_font = fit_surah_title(
        draw, surah_number, font_path, center=title_center
    )
    draw_reference_surah_ornaments(image)
    # Keep the opening title ornaments and title aligned exactly like ayah frames.
    title_group = image.crop((0, 400, 1080, 760))
    image.paste((0, 0, 0, 0), (0, 400, 1080, 760))
    image.alpha_composite(title_group, (0, 360))
    draw.text(title_center, title_text, font=title_font, fill=(*accent, 255),
              anchor="mm", direction="rtl", language="ar",
              stroke_width=2, stroke_fill=(55, 34, 12, 190))
    
    # A single-ayah opening already shows its number in the gold medallion.
    # Keep a range label only when the video contains multiple ayahs, avoiding
    # a duplicate ayah number during the opening overlay.
    if start_ayah != end_ayah:
        digits = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
        start_text = str(start_ayah).translate(digits)
        end_text = str(end_ayah).translate(digits)
        range_text = f"الْآيَاتُ {start_text} - {end_text}"
        range_font = ImageFont.truetype(font_path, 54, layout_engine=ImageFont.Layout.RAQM)
        draw.text((540, 840), range_text, font=range_font,
                  fill=(255, 222, 142, 255), anchor="mm",
                  direction="rtl", language="ar",
                  stroke_width=2, stroke_fill=(35, 24, 12, 190))
    image.save(out)
    return "open_gold_brackets"

def probe(path: Path, *, allow_long_semantic_passage: bool = False, expected_dimensions: tuple[int, int] = (1080, 1920)) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_name,width,height", "-of", "json", str(path)
    ], text=True)
    data = json.loads(raw)
    video = next((s for s in data.get("streams", []) if "width" in s), None)
    audio = next((s for s in data.get("streams", []) if "codec_name" in s and "width" not in s), None)
    duration = float(data["format"]["duration"])
    if not video or (video["width"], video["height"]) != expected_dimensions:
        raise RuntimeError(f"Preview dimensions are not {expected_dimensions[0]}x{expected_dimensions[1]}: {path}")
    if not audio or audio["codec_name"] != "mp3":
        raise RuntimeError(f"Original MP3 audio stream was not preserved: {path}")
    if duration <= 0:
        raise RuntimeError(f"Preview has invalid duration: {duration}")
    if duration > 60.0 and not allow_long_semantic_passage:
        raise RuntimeError(f"Preview exceeds the absolute 60-second maximum: {duration:.3f}s")
    return {"duration_seconds": round(duration, 3), "width": expected_dimensions[0], "height": expected_dimensions[1],
            "video_codec": video["codec_name"], "audio_codec": audio["codec_name"]}


def create_lightweight_replay_preview(source: Path, destination: Path) -> None:
    """Create a compact 360x640 review copy while preserving the complete original MP3 stream."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(source), "-map", "0:v:0", "-map", "0:a:0",
        "-vf", "scale=360:640:flags=lanczos,setsar=1",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "30",
        "-maxrate", "500k", "-bufsize", "1000k",
        "-c:a", "copy", "-movflags", "+faststart", str(destination),
    ], check=True)
    if not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError("Lightweight replay preview was not created.")


def load_approved_backgrounds(catalog_path: Path = BACKGROUND_CATALOG) -> list[dict]:
    """Return only candidates explicitly approved and download-verified in the catalog."""
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    approved = [
        item for item in catalog.get("candidates", [])
        if item.get("approved") is True
        and item.get("user_approved") is True
        and item.get("download_verified") is True
        and str(item.get("direct_video_url", "")).startswith("https://videos.pexels.com/video-files/")
    ]
    if not approved:
        raise RuntimeError("No fully verified and user-approved background candidates are available.")
    for item in approved:
        item["background_type"] = "moving_video"
    return approved


def load_approved_photo_backgrounds(manifest_path: Path = BACKGROUND_PHOTO_MANIFEST) -> list[dict]:
    """Load downloaded photo backgrounds from the separate approved photo library."""
    catalog = json.loads(manifest_path.read_text(encoding="utf-8"))
    photos = []
    for item in catalog.get("candidates", []):
        relative_path = Path(str(item.get("local_path", "")))
        if not relative_path.parts or relative_path.is_absolute() or ".." in relative_path.parts:
            continue
        path = Path.cwd() / relative_path
        if not path.is_file():
            continue
        try:
            with Image.open(path) as photo:
                photo.verify()
        except (OSError, ValueError):
            continue
        photos.append({
            "id": item["id"],
            "description": item.get("description", item["id"]),
            "source_page_url": item.get("source_page_url", ""),
            "tags": item.get("tags", []),
            "path": str(path),
            "background_type": "photo",
            "duration_seconds": None,
        })
    if not photos:
        raise RuntimeError("No downloaded photo backgrounds from data/background_photos_manifest.json are available.")
    return photos


def prepare_moving_background(candidate: dict, destination: Path) -> dict:
    """Download and validate one approved moving background before rendering."""
    download_background(candidate["direct_video_url"], destination)
    if destination.stat().st_size < 100_000:
        raise RuntimeError(f"Background download is missing or unexpectedly small: {candidate['id']}")
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "format=duration:stream=codec_name,width,height", "-of", "json", str(destination)
    ], text=True)
    metadata = json.loads(raw)
    streams = metadata.get("streams", [])
    if not streams or streams[0].get("codec_name") not in {"h264", "hevc", "vp9", "av1"}:
        raise RuntimeError(f"Background is not a valid moving video stream: {candidate['id']}")
    duration = float(metadata.get("format", {}).get("duration") or candidate.get("duration_seconds") or 0)
    if duration <= 0:
        raise RuntimeError(f"Background duration could not be verified: {candidate['id']}")
    return {
        "id": candidate["id"],
        "duration_seconds": round(duration, 3),
        "description": candidate.get("description", candidate["id"]),
        "source_page_url": candidate.get("source_page_url", ""),
        "codec": streams[0].get("codec_name"),
        "width": streams[0].get("width"),
        "height": streams[0].get("height"),
    }



def photo_motion_filter() -> str:
    """Apply the existing smooth centered 0–30% zoom with sub-pixel-stable output.

    Render the zoom/pan at 2x resolution, then downsample with Lanczos.
    This reduces visible one-pixel crop-position stepping from zoompan while
    preserving the original zoom curve, 12-second cycle, and centered framing.
    """
    return (
        "[0:v]scale=2160:3840:force_original_aspect_ratio=increase,crop=2160:3840,"
        "zoompan=z='1.15-0.15*cos(2*PI*on/360)':"
        "x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':"
        "d=1:s=2160x3840:fps=30,"
        "scale=1080:1920:flags=lanczos,setsar=1[bg];"
    )


TELEGRAM_MAX_VIDEO_BYTES = 50 * 1024 * 1024
SEMANTIC_VIDEO_TARGET_BYTES = 46 * 1024 * 1024
SEMANTIC_VIDEO_MIN_BITRATE_KBPS = 900


def calculate_semantic_video_maxrate_kbps(
    duration_seconds: float,
    audio_paths: list[Path],
    target_bytes: int = SEMANTIC_VIDEO_TARGET_BYTES,
) -> int:
    """Budget Yasser semantic video bitrate to keep the full MP4 Telegram-sendable."""
    if not math.isfinite(duration_seconds) or duration_seconds <= 0:
        raise ValueError("Semantic video duration must be finite and positive.")
    audio_bytes = sum(path.stat().st_size for path in audio_paths)
    video_budget = target_bytes - audio_bytes - 1024 * 1024
    if video_budget <= 0:
        raise RuntimeError("Full semantic-passage audio alone leaves no safe Telegram video-size budget.")
    bitrate_kbps = int(video_budget * 8 / duration_seconds / 1000)
    if bitrate_kbps < SEMANTIC_VIDEO_MIN_BITRATE_KBPS:
        raise RuntimeError(
            "Full semantic passage cannot fit Telegram's 50 MiB upload limit "
            "at the minimum safe 1080x1920 video bitrate; refusing to split or truncate it."
        )
    return min(6000, bitrate_kbps)


def audio_duration_seconds(path: Path) -> float:
    """Return the measured duration of one ayah audio file; zero means probe unavailable."""
    try:
        raw = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path)
        ], text=True)
        duration = float(raw.strip())
        return duration if duration > 0 else 0.0
    except (OSError, subprocess.SubprocessError, ValueError):
        # A missing/failed probe must never stop a review preview. The renderer
        # falls back to the longest verified approved background.
        return 0.0


def calculate_display_intervals_from_alignment(
    display_chunks: list[dict],
    aligned_words: list[list],
    audio_duration: float,
    minimum_confidence: float = 0.30,
) -> dict[int, list[tuple[float, float]]] | None:
    """Convert Quran word timestamps, including recitation backtracks, into screen intervals.

    Returns None unless every canonical word is represented, timestamps are valid,
    and every display chunk is heard. No proportional or silence-based timing fallback.
    """
    def reject(reason: str):
        print(f"[QURAN_ALIGNMENT] stage=validation result=rejected reason={reason}")
        return None

    if not display_chunks:
        return reject("no_display_chunks")
    if not aligned_words:
        return reject("no_aligned_word_events")
    if not math.isfinite(audio_duration) or audio_duration <= 0:
        return reject("invalid_audio_duration")
    ranges = []
    cursor = 1
    for chunk in display_chunks:
        count = int(chunk.get("word_count", 0))
        if count < 1:
            return reject("display_chunk_has_no_quran_words")
        ranges.append((cursor, cursor + count))
        cursor += count
    expected_words = set(range(1, cursor))
    events = []
    seen_words = set()
    word_sequence = []
    previous_start = -1
    duration_ms = audio_duration * 1000
    for item in aligned_words:
        if not isinstance(item, (list, tuple)) or len(item) < 4:
            return reject("malformed_aligned_word_event")
        try:
            word, start_ms, end_ms, confidence = int(item[0]), float(item[1]), float(item[2]), float(item[3])
        except (TypeError, ValueError):
            return None
        if (word not in expected_words or not math.isfinite(start_ms) or not math.isfinite(end_ms)
                or not math.isfinite(confidence) or confidence < minimum_confidence
                or start_ms < 0 or end_ms <= start_ms or end_ms > duration_ms + 250
                or start_ms < previous_start):
            return reject(f"invalid_word_event word={word} confidence={confidence:.3f} start_ms={start_ms:.1f} end_ms={end_ms:.1f}")
        previous_start = start_ms
        seen_words.add(word)
        word_sequence.append(word)
        chunk_index = next((i for i, (first, after) in enumerate(ranges) if first <= word < after), None)
        if chunk_index is None:
            return reject("aligned_word_not_mapped_to_display_chunk")
        events.append((chunk_index, start_ms / 1000.0))
    if seen_words != expected_words or not events or events[0][0] != 0:
        missing = sorted(expected_words - seen_words)
        return reject(f"incomplete_word_coverage missing={missing[:12]} event_count={len(events)}")

    # Validate the heard canonical-word sequence, not just set coverage.
    # A repetition may jump back to an earlier word, but it must then replay
    # every intervening canonical word in order before normal progression
    # resumes. Any unexplained reorder fails closed to the full-ayah screen.
    expected_next = 1
    replay_next = None
    replay_resume = None
    for word in word_sequence:
        if replay_next is not None:
            if word == replay_next and word < replay_resume:
                replay_next += 1
            elif word == replay_resume:
                expected_next = replay_resume + 1
                replay_next = None
                replay_resume = None
            else:
                return reject(f"unexpected_repetition_sequence word={word} expected_next={expected_next} replay_next={replay_next} replay_resume={replay_resume}")
        elif word == expected_next:
            expected_next += 1
        elif word < expected_next:
            replay_next = word + 1
            replay_resume = expected_next
        else:
            return reject(f"canonical_word_order_jump word={word} expected_next={expected_next}")
    if expected_next != cursor or replay_next is not None:
        return reject(f"canonical_sequence_incomplete expected_next={expected_next} expected_end={cursor} replay_next={replay_next}")

    runs = []
    for chunk_index, timestamp in events:
        if runs and runs[-1][0] == chunk_index:
            continue
        if runs and timestamp <= runs[-1][1]:
            return reject("non_increasing_display_chunk_timestamps")
        runs.append((chunk_index, timestamp))
    if len({index for index, _ in runs}) != len(display_chunks):
        return reject(f"not_all_display_chunks_heard heard={len({index for index, _ in runs})} expected={len(display_chunks)}")
    intervals: dict[int, list[tuple[float, float]]] = {i: [] for i in range(len(display_chunks))}
    for i, (chunk_index, start_time) in enumerate(runs):
        end_time = runs[i + 1][1] if i + 1 < len(runs) else audio_duration
        start_time = 0.0 if i == 0 else start_time
        if end_time - start_time < 0.08:
            return reject(f"display_interval_too_short chunk={chunk_index} duration={end_time-start_time:.3f}")
        intervals[chunk_index].append((start_time, end_time))
    return intervals


_QURAN_ALIGNER_MODEL = None


def align_ayah_display_intervals(
    audio_path: Path,
    surah_number: int,
    ayah_number: int,
    verse: dict,
    display_chunks: list[dict],
    audio_duration: float,
    context_audio_path: Path | None = None,
    context_offset: float = 0.0,
) -> dict[int, list[tuple[float, float]]] | None:
    """Align Yasser against full-chapter audio with neighboring-ayah context."""
    global _QURAN_ALIGNER_MODEL
    try:
        from quran_word_align.align import Model, align_recording, letters, mushaf_words
        words = mushaf_words("hafs")
        canonical = words.get((surah_number, ayah_number))
        if not canonical:
            print(f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} stage=canonical result=rejected reason=canonical_ayah_missing")
            return None
        source_tokens = [letters(token) for token in verse["arabic"].split()]
        source_tokens = [token for token in source_tokens if token]
        canonical_tokens = [letters(token) for _, token in canonical]
        if source_tokens != canonical_tokens:
            print(f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} stage=canonical result=rejected reason=source_text_mismatch source_words={len(source_tokens)} canonical_words={len(canonical_tokens)}")
            return None
        cursor = 1
        for chunk in display_chunks:
            count = sum(1 for token in chunk["arabic"].split() if letters(token))
            chunk["word_count"] = count
            cursor += count
        if cursor - 1 != len(canonical):
            print(f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} stage=chunk_map result=rejected reason=chunk_word_count_mismatch chunk_words={cursor-1} canonical_words={len(canonical)}")
            return None
        # Separate Arabic CTC backend used only when Yasser is the selected reciter.
        # Maher continues through the existing Quran-specific aligner unchanged.
        if os.environ.get("ENABLE_ARABIC_CTC_ALIGNER") == "1":
            try:
                from arabic_ctc_aligner import align_audio
                if context_audio_path is None or not context_audio_path.is_file() or context_offset < 0:
                    raise RuntimeError("Contextual Arabic CTC alignment requires the original chapter audio and a valid ayah offset.")
                # Keep inference bounded: use only nearby spoken words as anchors,
                # never the whole chapter prefix. Yasser's own chapter recording
                # determines every word timestamp; Maher's timings are not reused.
                target_word_count = len(canonical)
                next_ayah_number = ayah_number + 1
                next_ayah_words = words.get((surah_number, next_ayah_number)) or []
                previous_ayah_words = words.get((surah_number, ayah_number - 1)) or []
                preceding_context = previous_ayah_words[-3:]
                following_context = next_ayah_words[:3]
                preceding_word_count = len(preceding_context)
                context_tokens = (
                    [token for _, token in preceding_context]
                    + [token for _, token in canonical]
                    + [token for _, token in following_context]
                )
                context_text = " ".join(context_tokens)
                chapter_duration = audio_duration_seconds(context_audio_path)
                crop_start = max(0.0, context_offset - 15.0)
                context_end = min(
                    chapter_duration,
                    context_offset + audio_duration + (12.0 if following_context else 2.0),
                )
                if context_end <= context_offset + audio_duration * 0.95:
                    raise RuntimeError("Short chapter context ends before the target ayah is fully represented.")
                if context_end - crop_start > 90.0:
                    crop_start = max(0.0, context_end - 90.0)
                if context_offset < crop_start or context_end <= crop_start:
                    raise RuntimeError("Target ayah falls outside the bounded chapter context.")
                with tempfile.TemporaryDirectory(prefix="quran-ctc-short-context-") as temp_dir:
                    context_crop = Path(temp_dir) / "chapter_context.wav"
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-v", "error", "-i", str(context_audio_path),
                            "-af", f"atrim=start={crop_start:.3f}:end={context_end:.3f},asetpts=PTS-STARTPTS",
                            "-vn", "-ac", "1", "-ar", "16000",
                            "-c:a", "pcm_s16le", str(context_crop),
                        ],
                        check=True, capture_output=True,
                    )
                    chapter_events = align_audio(context_crop, context_text)
                target_events = []
                next_ayah_first_event = None
                ayah_offset_in_crop_ms = (context_offset - crop_start) * 1000.0
                for event in chapter_events:
                    local_word = int(event[0])
                    if preceding_word_count < local_word <= preceding_word_count + target_word_count:
                        target_events.append([
                            local_word - preceding_word_count,
                            float(event[1]) - ayah_offset_in_crop_ms,
                            float(event[2]) - ayah_offset_in_crop_ms,
                            float(event[3]),
                        ])
                    elif following_context and local_word == preceding_word_count + target_word_count + 1:
                        next_ayah_first_event = event
                next_anchor_log = (
                    f" next_ayah={next_ayah_number} next_start_ms={float(next_ayah_first_event[1]):.1f}"
                    f" next_confidence={float(next_ayah_first_event[3]):.3f}"
                    if next_ayah_first_event else " next_ayah_anchor=missing"
                )
                print(
                    f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} "
                    f"stage=arabic_ctc_short_context result=completed "
                    f"context_words_before={preceding_word_count} context_words_after={len(following_context)} crop_start={crop_start:.3f}s "
                    f"preceding_words={preceding_word_count} target_events={len(target_events)} "
                    f"context_end={context_end:.3f}s{next_anchor_log}"
                )
                ctc_intervals = calculate_display_intervals_from_alignment(
                    display_chunks, target_events, audio_duration,
                )
                print(
                    f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} "
                    f"stage=arabic_ctc_short_context_final result={'accepted' if ctc_intervals is not None else 'rejected'}"
                )
                if ctc_intervals is not None:
                    return ctc_intervals
            except Exception as ctc_error:
                print(
                    f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} "
                    f"stage=arabic_ctc_short_context result=rejected error_type={type(ctc_error).__name__} "
                    f"error={str(ctc_error)[:400]}"
                )
        if _QURAN_ALIGNER_MODEL is None:
            _QURAN_ALIGNER_MODEL = Model()
        print(f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} stage=model result=started duration={audio_duration:.3f}s chunks={len(display_chunks)} canonical_words={len(canonical)}")
        result = align_recording(
            surah_number, audio_path, words, _QURAN_ALIGNER_MODEL,
            windows=[(ayah_number, 0.0, audio_duration)], margin=0.0,
        )
        aligned = result.get(ayah_number) or result.get(str(ayah_number))
        print(f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} stage=original result=completed aligned_events={len(aligned or [])}")
        original_intervals = calculate_display_intervals_from_alignment(
            display_chunks, aligned or [], audio_duration,
        )
        print(f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} stage=original_final result={'accepted' if original_intervals is not None else 'rejected'}")
        if context_audio_path is not None and context_audio_path.is_file() and context_offset >= 0:
            # First align the original chapter recording, constrained to the exact
            # Quran Foundation ayah window. The aligner still receives the preceding
            # and following canonical words as context, but may not pull this ayah's
            # words into a neighboring verse's audio.
            chapter_result = align_recording(
                surah_number, context_audio_path, words, _QURAN_ALIGNER_MODEL,
                windows=[(ayah_number, context_offset, context_offset + audio_duration)],
                margin=0.0,
            )
            chapter_aligned = chapter_result.get(ayah_number) or chapter_result.get(str(ayah_number)) or []
            shifted = [
                [
                    event[0],
                    float(event[1]) - context_offset * 1000,
                    float(event[2]) - context_offset * 1000,
                    event[3],
                ]
                for event in chapter_aligned
            ]
            print(
                f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} "
                f"stage=official_chapter_window result=completed margin=0.000s "
                f"window_start={context_offset:.3f}s window_end={context_offset + audio_duration:.3f}s "
                f"aligned_events={len(shifted)}"
            )
            chapter_intervals = calculate_display_intervals_from_alignment(
                display_chunks, shifted, audio_duration,
            )
            print(
                f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} "
                f"stage=official_chapter_window_final result={'accepted' if chapter_intervals is not None else 'rejected'}"
            )
            if chapter_intervals is not None:
                return chapter_intervals

            # Secondary diagnostic only: bounded PCM crop with a one-second margin.
            # Its timestamps are shifted back by the known provider offset; validation
            # remains strict and this path can never override a rejected alignment.
            context_padding = 2.0
            window_start = max(0.0, context_offset - context_padding)
            window_end = context_offset + audio_duration + context_padding
            with tempfile.TemporaryDirectory(prefix="quran-ayah-align-") as temp_dir:
                cropped_audio_path = Path(temp_dir) / "ayah_context.wav"
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-v", "error",
                        "-ss", f"{window_start:.3f}",
                        "-i", str(context_audio_path),
                        "-t", f"{window_end - window_start:.3f}",
                        "-vn", "-ac", "1", "-ar", "16000",
                        "-c:a", "pcm_s16le", str(cropped_audio_path),
                    ],
                    check=True,
                    capture_output=True,
                )
                local_ayah_start = context_offset - window_start
                local_ayah_end = local_ayah_start + audio_duration
                crop_result = align_recording(
                    surah_number, cropped_audio_path, words, _QURAN_ALIGNER_MODEL,
                    windows=[(ayah_number, local_ayah_start, local_ayah_end)],
                    margin=1.0,
                )
                crop_aligned = crop_result.get(ayah_number) or crop_result.get(str(ayah_number)) or []
                shifted_crop = [
                    [
                        event[0],
                        float(event[1]) + (window_start - context_offset) * 1000,
                        float(event[2]) + (window_start - context_offset) * 1000,
                        event[3],
                    ]
                    for event in crop_aligned
                ]
                print(
                    f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} "
                    f"stage=cropped_context result=completed margin=1.000s crop_start={window_start:.3f}s "
                    f"crop_end={window_end:.3f}s local_ayah_start={local_ayah_start:.3f}s "
                    f"aligned_events={len(shifted_crop)}"
                )
            crop_intervals = calculate_display_intervals_from_alignment(
                display_chunks, shifted_crop, audio_duration,
            )
            print(
                f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} "
                f"stage=cropped_context_final result={'accepted' if crop_intervals is not None else 'rejected'}"
            )
            return crop_intervals if crop_intervals is not None else original_intervals
        return original_intervals
    except Exception as exc:
        # Keep safe full-ayah fallback, but preserve the exact diagnostic reason in CI logs.
        print(f"[QURAN_ALIGNMENT] surah={surah_number} ayah={ayah_number} stage=exception result=rejected error_type={type(exc).__name__} error={str(exc)[:500]}")
        return None


def background_categories(item: dict) -> set[str]:
    """Return normalized visual categories for one approved background."""
    tags = item.get("tags", [])
    if not isinstance(tags, list):
        return set()
    return {str(tag).strip().lower() for tag in tags if isinstance(tag, str) and tag.strip()}


def choose_first_background(backgrounds: list[dict], start_index: int,
                            recent_ids: set[str], recent_categories: set[str]) -> dict:
    """Rotate deterministically while preferring assets and categories absent from recent posts."""
    if not backgrounds:
        raise ValueError("At least one approved background is required.")
    start = start_index % len(backgrounds)
    rotated = backgrounds[start:] + backgrounds[:start]
    # Keep the full mixed catalog in rotation: photos and videos are equally
    # eligible instead of silently limiting selection to moving footage.
    return min(
        rotated,
        key=lambda item: (
            item["id"] in recent_ids,
            len(background_categories(item) & recent_categories),
            rotated.index(item),
        ),
    )


def choose_cover_template(rotation_index: int, recent_cover_ids: set[str]) -> tuple[str, int]:
    """Choose the next cover template not used by the recent delivered posts."""
    for offset in range(len(COVER_TEMPLATE_IDS)):
        index = (rotation_index + offset) % len(COVER_TEMPLATE_IDS)
        template_id = COVER_TEMPLATE_IDS[index]
        if template_id not in recent_cover_ids:
            return template_id, index
    index = rotation_index % len(COVER_TEMPLATE_IDS)
    return COVER_TEMPLATE_IDS[index], index


def choose_background_for_ayah(backgrounds: list[dict], audio_duration: float,
                                used_ids: set[str] | None = None,
                                avoid_categories: set[str] | None = None,
                                avoid_ids: set[str] | None = None) -> dict:
    """Choose by rotation order while avoiding recent and already-used assets."""
    if not backgrounds:
        raise ValueError("At least one approved background is required.")
    used_ids = used_ids or set()
    avoid_categories = avoid_categories or set()
    avoid_ids = avoid_ids or set()
    available = [
        item for item in backgrounds
        if item["id"] not in used_ids and item["id"] not in avoid_ids
    ]
    # If history covers the whole pool, preserve within-video uniqueness first.
    if not available:
        available = [item for item in backgrounds if item["id"] not in used_ids]
    if not available:
        available = list(backgrounds)
    if audio_duration > 0:
        # Still photos cover any complete ayah; moving clips qualify only when
        # their verified duration covers the entire original recitation.
        suitable = [
            item for item in available
            if item.get("background_type") == "photo"
            or float(item.get("duration_seconds") or 0) >= audio_duration
        ]
        if suitable:
            pool = suitable
        else:
            best_duration = max(float(item.get("duration_seconds") or 0) for item in available)
            pool = [item for item in available
                    if float(item.get("duration_seconds") or 0) == best_duration]
    else:
        pool = available
    diverse = [item for item in pool if not (background_categories(item) & avoid_categories)]
    return (diverse or pool)[0]


def build_background_sequence(backgrounds: list[dict], start_index: int,
                              recent_ids: set[str],
                              recent_categories: set[str]) -> list[dict]:
    """Build a full photo-and-video rotation in catalog order, starting fresh."""
    if not backgrounds:
        raise ValueError("At least one approved background is required.")
    start = start_index % len(backgrounds)
    rotated = backgrounds[start:] + backgrounds[:start]
    first = choose_first_background(backgrounds, start, recent_ids, recent_categories)
    return [first] + [item for item in rotated if item["id"] != first["id"]]


def media_duration_seconds(path: Path) -> float:
    """Measure the muxed audio-only MP3 duration; zero means ffprobe could not verify it."""
    try:
        raw = subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ], text=True)
        duration = float(raw.strip())
        return duration if duration > 0 else 0.0
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0.0


def assemble_review_segments(segments: list[Path], audio_files: list[Path],
                             concat_path: Path, output_path: Path, work_dir: Path) -> dict:
    """Cut scenes exactly at ayah boundaries and stream-copy original recitation."""
    if not segments:
        raise ValueError("At least one rendered scene is required.")
    if len(audio_files) != len(segments):
        raise ValueError("Every rendered scene must have its matching original MP3 audio file.")
    concat_path.write_text(
        "".join(f"file '{segment.resolve()}\\n" for segment in segments),
        encoding="utf-8",
    )
    audio_concat_path = work_dir / "audio_segments.txt"
    audio_concat_path.write_text(
        "".join(f"file '{audio.resolve()}'\n" for audio in audio_files),
        encoding="utf-8",
    )
    audio_path = work_dir / "joined_original_audio.mp3"
    silent_video_path = work_dir / "synchronized_video_only.mp4"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_path),
        "-an", "-c:v", "copy", str(silent_video_path),
    ], check=True)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(audio_concat_path),
        "-c:a", "copy", str(audio_path),
    ], check=True)
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(silent_video_path), "-i", str(audio_path),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "copy", "-shortest",
        "-movflags", "+faststart", str(output_path),
    ], check=True)
    return {
        "transition": "synchronized_hard_cut_at_ayah_boundary",
        "transition_seconds": 0.0,
        "scene_count": len(segments),
        "audio_stream": "original_mp3_stream_copy",
        "audio_reencoded": False,
        "scene_video_stream_copied": True,
        "ayah_text_overlap": False,
        "crossfade_audio_offset": False,
    }

def render(batch_path: Path, report_path: Path, output_dir: Path, minimum_previews: int = 2, background_rotation_index: int = 0, visual_history_path: Path | None = None, full_quality_replay: bool = False) -> dict:
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if minimum_previews < 1:
        raise ValueError("minimum_previews must be positive.")
    if background_rotation_index < 0:
        raise ValueError("background_rotation_index must be non-negative.")
    if batch.get("batch_status") != "review_candidates_only" or report.get("rendering_allowed") is not False:
        raise ValueError("Only review-only batch inputs are accepted.")
    if report.get("telegram_delivery") is not False or report.get("auto_publish") is not False:
        raise ValueError("Delivery and publishing must remain disabled.")
    # Validate all selected ayahs before rendering. Maher retains the existing
    # duration-partition path; Yasser requires the entire reviewed semantic range.
    candidates = {x["candidate_id"]: x for x in batch.get("passages", [])}
    report_items = report.get("items", [])
    for item in report_items:
        if not item.get("status", "").startswith("audio_prepared"):
            continue
        source_candidate_id = item.get("source_candidate_id", item["candidate_id"])
        candidate = candidates.get(source_candidate_id)
        if not candidate:
            raise ValueError("Audio part references a missing source candidate.")
        requested = item.get("requested_verses")
        semantic_boundary_id = item.get("semantic_boundary_id")
        semantic_version = item.get("semantic_boundary_manifest_version")
        has_reviewed_semantic_boundary = (
            isinstance(semantic_boundary_id, str) and bool(semantic_boundary_id.strip())
            and semantic_version == 1
            and item.get("selected_reciter") == "Yasser Al-Dosari"
        )
        candidate_numbers = [int(v["ayah"]) for v in candidate["verses"]]
        replay_surah = int(candidate.get("surah_number", 0))
        replay_expected_count = YASSER_SHORT_SURAH_REPLAY_ALLOWLIST.get(replay_surah, (None, None))[1]
        has_full_surah_replay = (
            batch.get("batch_mode") == REPLAY_MODE
            and batch.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
            and candidate.get("replay_mode") == REPLAY_MODE
            and candidate.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
            and item.get("replay_mode") == REPLAY_MODE
            and item.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
            and item.get("selected_reciter") == "Yasser Al-Dosari"
            and replay_expected_count is not None
            and candidate.get("expected_ayah_count") == replay_expected_count
            and candidate_numbers == list(range(1, replay_expected_count + 1))
        )
        if not isinstance(requested, list) or not requested:
            raise ValueError("Audio requested ayahs are missing.")
        requested_numbers = [int(n) for n in requested]
        if has_full_surah_replay:
            if requested_numbers != candidate_numbers:
                raise ValueError("Yasser short-surah replay must request the entire allowlisted surah.")
        elif has_reviewed_semantic_boundary:
            if requested_numbers != candidate_numbers[:len(requested_numbers)]:
                raise ValueError("Reviewed Yasser passage must be the opening contiguous range of the source candidate.")
        elif requested_numbers != candidate_numbers:
            raise ValueError("Audio requested ayahs do not match the source candidate.")
        selected = item.get("selected_verses")
        start = candidate_numbers.index(int(selected[0])) if isinstance(selected, list) and selected and int(selected[0]) in candidate_numbers else -1
        if (start < 0 or [int(n) for n in selected] != candidate_numbers[start:start + len(selected)]):
            raise ValueError("Audio-selected ayahs do not match a contiguous requested slice.")
        if start != 0:
            raise ValueError("Preview must select the opening contiguous prefix of the requested ayahs.")
        if (has_reviewed_semantic_boundary or has_full_surah_replay) and [int(n) for n in selected] != requested_numbers:
            raise ValueError("A complete Yasser passage must be rendered in full; partial passage preview is forbidden.")
        if item.get("selected_reciter") == "Yasser Al-Dosari" and not (has_reviewed_semantic_boundary or has_full_surah_replay):
            raise ValueError("Yasser preview requires an approved semantic boundary or the exact short-surah replay allowlist.")
        audio_duration = item.get("duration_seconds")
        allowed_seconds = 60.0
        if (not isinstance(audio_duration, (int, float)) or audio_duration <= 0
                or (audio_duration > allowed_seconds and not (has_reviewed_semantic_boundary or has_full_surah_replay))):
            raise ValueError(
                f"Prepared audio exceeds the {allowed_seconds:g}-second limit without a reviewed Yasser semantic boundary."
            )
    output_dir.mkdir(parents=True, exist_ok=True)
    font_path = font_file()
    moving_backgrounds = load_approved_backgrounds()
    photo_backgrounds = load_approved_photo_backgrounds()
    visual_history_path = visual_history_path or Path("data/quran_visual_history.json")
    visual_history = load_visual_history(visual_history_path)
    recent_background_ids, recent_background_categories, recent_cover_ids = recent_visual_usage(visual_history)
    # Interleave the two libraries so a multi-ayah preview naturally uses
    # both moving footage and still photography instead of exhausting one pool.
    approved_backgrounds = []
    for index in range(max(len(moving_backgrounds), len(photo_backgrounds))):
        if index < len(moving_backgrounds):
            approved_backgrounds.append(moving_backgrounds[index])
        if index < len(photo_backgrounds):
            approved_backgrounds.append(photo_backgrounds[index])
    prepared_backgrounds = {}
    previews = []
    deferred_candidates = []
    for item in report_items:
        if not item.get("status", "").startswith("audio_prepared"):
            continue
        source_candidate_id = item.get("source_candidate_id", item["candidate_id"])
        candidate = candidates[source_candidate_id]
        candidate_by_number = {int(v["ayah"]): v for v in candidate["verses"]}
        numbers = item.get("selected_verses")
        if not isinstance(numbers, list) or not numbers or any(int(n) not in candidate_by_number for n in numbers):
            raise ValueError("Audio-selected ayahs are missing from the source candidate; refusing preview.")
        if numbers != list(range(int(numbers[0]), int(numbers[0]) + len(numbers))):
            raise ValueError("Audio-selected ayahs are not contiguous; refusing preview.")
        verses = [candidate_by_number[int(n)] for n in numbers]
        part_id = item["candidate_id"]
        work = output_dir / part_id
        work.mkdir(parents=True, exist_ok=True)
        # Rotate across the combined video+photo pool. The run-specific index
        # is supplied by GitHub Actions so consecutive Cron dispatches do not
        # keep starting at the same daily time slot.
        rotation_start = (background_rotation_index + len(previews)) % len(approved_backgrounds)
        background_sequence = build_background_sequence(
            approved_backgrounds, rotation_start,
            recent_background_ids, recent_background_categories,
        )
        used_backgrounds = []
        segments = []
        audio_files = []
        used_background_ids = set()
        used_background_categories = set()
        replay_surah_number = int(candidate.get("surah_number", 0))
        replay_ayah_count = YASSER_SHORT_SURAH_REPLAY_ALLOWLIST.get(replay_surah_number, (None, None))[1]
        reviewed_yasser_semantic = (
            item.get("selected_reciter") == "Yasser Al-Dosari"
            and isinstance(item.get("semantic_boundary_id"), str)
            and bool(item.get("semantic_boundary_id", "").strip())
            and item.get("semantic_boundary_manifest_version") == 1
            and numbers == item.get("requested_verses")
        ) or (
            batch.get("batch_mode") == REPLAY_MODE
            and batch.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
            and candidate.get("replay_mode") == REPLAY_MODE
            and candidate.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
            and item.get("replay_mode") == REPLAY_MODE
            and item.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
            and item.get("selected_reciter") == "Yasser Al-Dosari"
            and replay_ayah_count is not None
            and candidate.get("expected_ayah_count") == replay_ayah_count
            and len(candidate.get("verses", [])) == replay_ayah_count
            and numbers == list(range(1, replay_ayah_count + 1))
            and numbers == item.get("requested_verses")
        )
        video_maxrate = "6M"
        video_bufsize = "12M"
        if reviewed_yasser_semantic and not (
            batch.get("batch_mode") == REPLAY_MODE
            and candidate.get("replay_mode") == REPLAY_MODE
            and item.get("replay_mode") == REPLAY_MODE
        ):
            semantic_audio_paths = [
                Path(item["processed_audio_files"][str(int(number))])
                for number in numbers
            ]
            try:
                video_maxrate_kbps = calculate_semantic_video_maxrate_kbps(
                    float(item["duration_seconds"]), semantic_audio_paths
                )
            except RuntimeError as exc:
                # The complete ayah range is retained in the deferred record.
                # Never shorten a reviewed semantic passage to meet Telegram's limit.
                deferred_candidates.append({
                    "candidate_id": part_id,
                    "surah_number": int(candidate["surah_number"]),
                    "verses": [int(number) for number in numbers],
                    "selected_reciter": "Yasser Al-Dosari",
                    "status": "deferred_yasser_telegram_size_limit",
                    "reason": str(exc),
                    "semantic_boundary_id": item.get("semantic_boundary_id"),
                    "semantic_boundary_manifest_version": item.get("semantic_boundary_manifest_version"),
                    "replay_mode": item.get("replay_mode"),
                    "replay_allowlist_version": item.get("replay_allowlist_version"),
                })
                print(f"Deferred complete Yasser passage {part_id}: {exc}")
                continue
            video_maxrate = f"{video_maxrate_kbps}k"
            video_bufsize = f"{video_maxrate_kbps * 2}k"
        for index, verse in enumerate(verses):
            processed_audio = item.get("processed_audio_files", {}).get(str(int(verse["ayah"])))
            audio = (Path(processed_audio) if processed_audio else
                     Path(item["audio_file"]).parent / f"{int(candidate['surah_number']):03d}_{int(verse['ayah']):03d}.mp3")
            if not audio.is_file():
                raise FileNotFoundError(f"Whole-ayah audio file missing: {audio}")
            ayah_audio_duration = audio_duration_seconds(audio)
            # The opening must sit over live moving footage, never a still
            # photo. Keep the full mixed catalog rotation for later ayahs.
            background_pool = (
                [bg for bg in background_sequence
                 if bg.get("background_type") == "moving_video"]
                if index == 0 else background_sequence
            )
            if not background_pool:
                raise RuntimeError("The opening scene requires an approved moving-video background.")
            background_candidate = choose_background_for_ayah(
                background_pool, ayah_audio_duration, used_background_ids,
                recent_background_categories | used_background_categories,
                recent_background_ids,
            )
            used_background_ids.add(background_candidate["id"])
            used_background_categories.update(background_categories(background_candidate))
            if background_candidate["id"] not in prepared_backgrounds:
                if background_candidate.get("background_type") == "photo":
                    prepared_backgrounds[background_candidate["id"]] = {
                        "id": background_candidate["id"],
                        "description": background_candidate.get("description", background_candidate["id"]),
                        "source_page_url": background_candidate.get("source_page_url", ""),
                        "tags": background_candidate.get("tags", []),
                        "path": background_candidate["path"],
                        "background_type": "photo",
                        "width": None,
                        "height": None,
                    }
                else:
                    bg_path = output_dir / "background_assets" / f'{background_candidate["id"]}.mp4'
                    bg_path.parent.mkdir(parents=True, exist_ok=True)
                    prepared_backgrounds[background_candidate["id"]] = prepare_moving_background(
                        background_candidate, bg_path
                    )
                    prepared_backgrounds[background_candidate["id"]]["path"] = str(bg_path)
                    prepared_backgrounds[background_candidate["id"]]["background_type"] = "moving_video"
                    prepared_backgrounds[background_candidate["id"]]["tags"] = background_candidate.get("tags", [])
            background = Path(prepared_backgrounds[background_candidate["id"]]["path"])
            used_backgrounds.append(prepared_backgrounds[background_candidate["id"]])
            surah_number = int(candidate["surah_number"])
            if not 1 <= surah_number <= len(SURAH_NAMES):
                raise ValueError(f"Invalid surah number: {surah_number}")
            verse_payload = {"number": int(verse["ayah"]),
                             "arabic": verse["arabic_uthmani"],
                             "english": verse["english_saheeh_international"]}
            display_chunks = plan_ayah_display_chunks(verse_payload, font_path,
                                                       ayah_audio_duration)
            display_intervals = {0: [(0.0, ayah_audio_duration)]}
            synchronization_method = "single_complete_ayah"
            if len(display_chunks) > 1:
                context_path_value = item.get("alignment_context_audio_files", {}).get(str(int(verse["ayah"])))
                context_offset = float(item.get("alignment_context_offsets_seconds", {}).get(str(int(verse["ayah"])), 0.0))
                display_intervals = align_ayah_display_intervals(
                    audio, surah_number, int(verse["ayah"]), verse_payload,
                    display_chunks, ayah_audio_duration,
                    Path(context_path_value) if context_path_value else None,
                    context_offset,
                )
                if display_intervals is not None:
                    synchronization_method = "quran_word_alignment"
                else:
                    synchronization_method = "full_ayah_fallback"
                    # Fail closed: never guess phrase timing. Keep the exact
                    # complete ayah and its translation visible for the whole audio.
                    display_chunks = [{
                        "arabic": verse_payload["arabic"],
                        "english": verse_payload["english"],
                        "word_count": len(verse_payload["arabic"].split()),
                    }]
                    display_intervals = {0: [(0.0, ayah_audio_duration)]}
            frame_paths = []
            for chunk_index, chunk in enumerate(display_chunks):
                frame = work / (
                    f"ayah_{int(verse['ayah']):03d}_display_{chunk_index + 1:02d}.png"
                )
                make_frame(
                    verse_payload, surah_number, index, frame, font_path,
                    SURAH_NAMES_TASHKEEL[surah_number - 1],
                    include_surah_header=False,
                    arabic_display_text=chunk["arabic"],
                    english_display_text=chunk["english"],
                    show_ayah_number=(chunk_index == 0),
                )
                frame_paths.append(frame)

            segment = work / f"segment_{index:02d}.mp4"
            background_input = (
                ["-loop", "1", "-framerate", "30", "-i", str(background)]
                if background_candidate.get("background_type") == "photo"
                else ["-stream_loop", "-1", "-i", str(background)]
            )
            command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                       *background_input, "-i", str(audio)]
            for frame_path in frame_paths:
                command.extend(["-loop", "1", "-framerate", "30", "-i", str(frame_path)])

            if index == 0:
                # The opening title is an overlay on the first ayah segment.
                # It adds no silent lead-in and does not change the audio stream.
                intro = work / "opening_title_overlay.png"
                scheduled_cover_index = (background_rotation_index + len(previews)) % len(COVER_TEMPLATE_IDS)
                cover_template_id, cover_rotation_index = choose_cover_template(
                    scheduled_cover_index, recent_cover_ids,
                )
                make_intro_frame(
                    surah_number, int(numbers[0]), int(numbers[-1]),
                    intro, font_path, SURAH_NAMES_TASHKEEL[surah_number - 1],
                    cover_rotation_index=cover_rotation_index,
                )
                command.extend(["-loop", "1", "-framerate", "30", "-i", str(intro)])

            background_filter = photo_motion_filter()
            filters = [background_filter.rstrip(";")]
            current = "bg"
            frame_input_start = 2
            for chunk_index, chunk in enumerate(display_chunks):
                windows = display_intervals.get(chunk_index, [])
                if not windows:
                    raise RuntimeError("A Quran display chunk has no audio-grounded interval.")
                enable = "+".join(
                    f"(gte(t,{start_time:.6f})*lt(t,{end_time:.6f}))"
                    for start_time, end_time in windows
                )
                output_label = f"ayah_display_{chunk_index}"
                filters.append(
                    f"[{current}][{frame_input_start + chunk_index}:v]"
                    f"overlay=0:0:enable='{enable}'"
                    f"[{output_label}]"
                )
                current = output_label

            if index == 0:
                intro_input_index = frame_input_start + len(frame_paths)
                fade_start = INTRO_DURATION_SECONDS - INTRO_FADE_SECONDS
                filters.append(
                    f"[{intro_input_index}:v]format=rgba,fade=t=out:st={fade_start:g}:"
                    f"d={INTRO_FADE_SECONDS:g}:alpha=1[intro]"
                )
                filters.append(f"[{current}][intro]overlay=0:0:format=auto[v]")
                current = "v"
            filter_complex = ";".join(filters)
            command.extend([
                "-filter_complex", filter_complex,
                "-map", f"[{current}]", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-maxrate", video_maxrate,
                "-bufsize", video_bufsize,
                "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest",
                "-movflags", "+faststart", str(segment)
            ])
            subprocess.run(command, check=True)
            segments.append(segment)
            audio_files.append(audio)
        concat = work / "segments.txt"
        output = output_dir / f"{part_id}_REVIEW_ONLY.mp4"
        transition_info = assemble_review_segments(segments, audio_files, concat, output, work)
        is_short_surah_replay = (
            batch.get("batch_mode") == REPLAY_MODE
            and candidate.get("replay_mode") == REPLAY_MODE
            and item.get("replay_mode") == REPLAY_MODE
            and item.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
        )
        allow_long_semantic_passage = (
            item.get("selected_reciter") == "Yasser Al-Dosari"
            and numbers == item.get("requested_verses")
            and (
                (isinstance(item.get("semantic_boundary_id"), str)
                 and bool(item.get("semantic_boundary_id", "").strip())
                 and item.get("semantic_boundary_manifest_version") == 1)
                or (
                    batch.get("batch_mode") == REPLAY_MODE
                    and candidate.get("replay_mode") == REPLAY_MODE
                    and item.get("replay_mode") == REPLAY_MODE
                    and item.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
                    and candidate.get("replay_allowlist_version") == REPLAY_ALLOWLIST_VERSION
                    and candidate.get("expected_ayah_count") == len(candidate.get("verses", []))
                    and numbers == list(range(1, len(candidate.get("verses", [])) + 1))
                    and int(candidate.get("surah_number", 0)) in YASSER_SHORT_SURAH_REPLAY_ALLOWLIST
                )
            )
        )
        if is_short_surah_replay and not full_quality_replay:
            lightweight_output = output_dir / f"{part_id}_LIGHT_REVIEW.mp4"
            create_lightweight_replay_preview(output, lightweight_output)
            output.unlink(missing_ok=True)
            output = lightweight_output
            info = probe(output, allow_long_semantic_passage=True, expected_dimensions=(360, 640))
        else:
            info = probe(output, allow_long_semantic_passage=allow_long_semantic_passage)
        if not is_short_surah_replay and output.is_file() and output.stat().st_size > TELEGRAM_MAX_VIDEO_BYTES:
            actual_size = output.stat().st_size
            output.unlink()
            deferred_candidates.append({
                "candidate_id": part_id,
                "surah_number": int(candidate["surah_number"]),
                "verses": [int(number) for number in numbers],
                "selected_reciter": item.get("selected_reciter", ""),
                "status": "deferred_yasser_telegram_size_limit",
                "reason": (
                    f"Complete preview was {actual_size} bytes, above Telegram's "
                    "50 MiB limit; the full passage was discarded, never truncated."
                ),
                "semantic_boundary_id": item.get("semantic_boundary_id"),
                "semantic_boundary_manifest_version": item.get("semantic_boundary_manifest_version"),
                "replay_mode": item.get("replay_mode"),
                "replay_allowlist_version": item.get("replay_allowlist_version"),
            })
            print(f"Deferred complete passage {part_id}: rendered MP4 exceeds Telegram's 50 MiB limit.")
            continue
        preview_limit = 60.0
        if info["duration_seconds"] > preview_limit and not allow_long_semantic_passage:
            raise RuntimeError(
                f"Rendered preview exceeds the {preview_limit:g}-second limit without a reviewed Yasser semantic boundary: "
                f"{info['duration_seconds']:.3f}s"
            )
        previews.append({
            "candidate_id": part_id,
            "source_candidate_id": source_candidate_id,
            "part_index": int(item.get("part_index", 1)),
            "part_count": int(item.get("part_count", 1)),
            "surah_number": int(candidate["surah_number"]),
            "verses": numbers,
            "background": used_backgrounds[0],
            "background_sequence": used_backgrounds,
            "background_categories": sorted(set().union(*(background_categories(x) for x in used_backgrounds))),
            "cover_template_id": cover_template_id,
            "visual_transition": transition_info,
            "cover_rotation_index": cover_rotation_index,
            "file": str(output),
            **info,
            "review_only": True,
            "audio_approved": False,
            "rendering_approved": False,
            "text_audio_synchronization": synchronization_method,
            "selected_reciter": item.get("selected_reciter", ""),
            "semantic_boundary_id": item.get("semantic_boundary_id"),
            "semantic_boundary_manifest_version": item.get("semantic_boundary_manifest_version"),
            "replay_mode": item.get("replay_mode"),
            "replay_allowlist_version": item.get("replay_allowlist_version"),
            "telegram_delivery": False,
            "auto_publish": False,
        })
        # One Telegram review video is sent per scheduled slot. Continue past
        # whole passages that cannot fit, but stop as soon as one full preview fits.
        # The dedicated replay batch is an explicit 13-surah review package:
        # render every candidate that fits instead of stopping after the normal
        # one-or-two-preview scheduled slot.
        if batch.get("batch_mode") != REPLAY_MODE and len(previews) >= minimum_previews:
            break
    result = {
        "status": "review_only_previews_rendered" if previews else "no_review_preview_fit_telegram_limit",
        "preview_count": len(previews),
        "items": previews,
        "deferred_candidates": deferred_candidates,
        "production_approved": False,
        "telegram_delivery": False,
        "auto_publish": False,
        "background_type": "mixed_moving_video_and_photo",
        "background_source": "Approved Pexels moving-video catalog plus downloaded photo manifest",
        "background_library_counts": {
            "moving_video": len(moving_backgrounds),
            "photo": len(photo_backgrounds),
            "combined": len(approved_backgrounds),
        },
        "background_rotation": [prepared_backgrounds[k] for k in prepared_backgrounds],
        "background_rotation_enabled": True,
        "background_rotation_start_index": background_rotation_index % len(approved_backgrounds),
        "cover_rotation_enabled": True,
        "cover_rotation_count": len(COVER_TEMPLATE_IDS),
        "cover_rotation_start_index": background_rotation_index % len(COVER_TEMPLATE_IDS),
        "visual_history_source": str(visual_history_path),
        "cross_video_background_history_enabled": True,
        "recent_background_history_window": 6,
        "recent_cover_history_window": 3,
        "scene_transition": {"type": "synchronized_hard_cut_at_ayah_boundary", "duration_seconds": 0.0, "audio_reencoded": False, "ayah_text_overlap": False},
        "opening_title_overlay": {"included_in_video": True, "background_is_transparent": True, "duration_seconds": INTRO_DURATION_SECONDS, "fade_seconds": INTRO_FADE_SECONDS, "fade_start_seconds": INTRO_DURATION_SECONDS - INTRO_FADE_SECONDS, "ayah_visible_from_seconds": 0, "audio_starts_at_seconds": 0, "transition": "transparent_title_overlay_fades_over_first_ayah", "template_count": len(COVER_TEMPLATE_IDS), "title_font": "Amiri Bold", "title_vocalization": "full_tashkeel"},
        "note": "The full approved photo-and-video catalog is rotated in catalog order with persistent recent-use avoidance. Ayah scenes cut exactly at audio boundaries without crossfading text; original MP3 recitation is stream-copied. The opening surah title and ayah-range layer has a transparent background and fades out over the first 0.8 seconds beginning at 0.4 seconds, so the first complete ayah and its translation remain visible from t=0 underneath it. The approved ornament, Amiri Bold title, background, and original recitation are unchanged; the video remains review-only.",
    }
    (output_dir / "preview_report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    # Persist the report even when every complete semantic passage is too large.
    # The scheduled workflow can then record all such ayahs in its durable ledger
    # before failing closed without sending a video.
    if batch.get("batch_mode") == REPLAY_MODE:
        if not previews:
            raise RuntimeError(
                f"No complete Yasser short-surah replay preview fit; "
                f"{len(deferred_candidates)} full surah(s) remain deferred."
            )
    elif len(previews) < minimum_previews:
        raise RuntimeError(
            f"At least {minimum_previews} review previews are required; "
            f"{len(deferred_candidates)} complete semantic passage(s) were deferred."
        )
    return result


def scheduled_background_rotation_index(now: datetime, background_count: int) -> int:
    """Choose a daily slot across every approved background, regardless of catalog size."""
    if background_count < 1:
        raise ValueError("At least one approved background is required.")
    slot = {3: 0, 11: 1, 17: 2}.get(now.hour, now.hour % 3)
    return (int(now.strftime("%j")) * 3 + slot) % background_count


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", type=Path, required=True)
    parser.add_argument("--audio-report", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("output/quran_review_previews"))
    parser.add_argument("--full-quality-replay", action="store_true",\n                        help="Keep original 1080x1920 replay renders; never create 360x640 review copies.")\n    parser.add_argument("--minimum-previews", type=int, default=2,
                        help="Minimum number of distinct review previews required.")
    parser.add_argument("--background-rotation-index", type=int, default=None,
                        help="Starting index for the approved background rotation; defaults to a daily UTC schedule slot.")
    parser.add_argument("--visual-history", type=Path, default=Path("data/quran_visual_history.json"),
                        help="Persistent visual history updated only after confirmed Telegram delivery.")
    args = parser.parse_args()
    rotation_index = args.background_rotation_index
    if rotation_index is None:
        now = datetime.now(timezone.utc)
        total_backgrounds = len(load_approved_backgrounds()) + len(load_approved_photo_backgrounds())
        rotation_index = scheduled_background_rotation_index(now, total_backgrounds)
    print(json.dumps(render(args.batch, args.audio_report, args.output_dir,
                            minimum_previews=args.minimum_previews,
                            background_rotation_index=rotation_index,
                            visual_history_path=args.visual_history,\n                            full_quality_replay=args.full_quality_replay), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
