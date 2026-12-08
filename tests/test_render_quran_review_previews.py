import json
import math
import sys
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import render_quran_review_previews as renderer
from render_quran_review_previews import (render, SURAH_NAMES, fit_translation_lines,
                                            fit_arabic_lines, fit_surah_title_font, font_file,
                                            make_frame, make_intro_frame, probe)


class ReviewPreviewRendererTests(unittest.TestCase):
    def test_semantic_video_bitrate_budget_scales_with_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "passage.mp3"
            audio.write_bytes(b"a" * (2 * 1024 * 1024))
            short_rate = renderer.calculate_semantic_video_maxrate_kbps(60.0, [audio])
            long_rate = renderer.calculate_semantic_video_maxrate_kbps(90.0, [audio])
            self.assertLess(long_rate, short_rate)
            self.assertLessEqual(short_rate, 6000)

    def test_semantic_video_bitrate_budget_fails_closed_if_telegram_size_is_impossible(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = Path(tmp) / "passage.mp3"
            audio.write_bytes(b"a" * (2 * 1024 * 1024))
            with self.assertRaisesRegex(RuntimeError, "refusing to split or truncate"):
                renderer.calculate_semantic_video_maxrate_kbps(600.0, [audio])

    def test_photo_background_filter_has_continuous_zoom_and_pan(self):
        photo_filter = renderer.photo_motion_filter()
        self.assertIn("zoompan=", photo_filter)
        self.assertIn("1.15-0.15*cos(2*PI*on/360)", photo_filter)
        self.assertIn("x='iw/2-iw/zoom/2'", photo_filter)
        self.assertIn("y='ih/2-ih/zoom/2'", photo_filter)
        self.assertIn("fps=30", photo_filter)
        # Supersample the same zoom at 2x resolution to reduce crop-pixel stepping,
        # then downsample smoothly; keep the original 0–30% zoom curve unchanged.
        self.assertIn("scale=2160:3840", photo_filter)
        self.assertIn("d=1:s=2160x3840:fps=30", photo_filter)
        self.assertIn("scale=1080:1920:flags=lanczos", photo_filter)
        self.assertNotIn("min(zoom+", photo_filter)

    def test_scheduled_rotation_uses_the_full_approved_background_count(self):
        from datetime import datetime, timezone
        for count in (4, 11, 16, 27):
            index = renderer.scheduled_background_rotation_index(
                datetime(2026, 11, 8, 18, 0, tzinfo=timezone.utc), count
            )
            self.assertGreaterEqual(index, 0)
            self.assertLess(index, count)
        with self.assertRaisesRegex(ValueError, "At least one approved background"):
            renderer.scheduled_background_rotation_index(
                datetime(2026, 11, 8, tzinfo=timezone.utc), 0
            )

    def test_arabic_layout_keeps_every_word_and_fits_compact_block(self):
        image = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(image)
        original = "بِسْمِ اللَّهِ الرَّحْمَٰنِ الرَّحِيمِ وَالْحَمْدُ لِلَّهِ رَبِّ الْعَالَمِينَ"
        font, lines, line_height = fit_arabic_lines(draw, original, font_file())
        self.assertLessEqual(len(lines), 4)
        self.assertEqual(" ".join(lines), original)
        self.assertGreaterEqual(font.size, 48)
        self.assertGreater(line_height, font.size)

    def test_arabic_one_letter_particle_is_not_left_alone_on_a_line(self):
        image = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(image)
        original = " ".join(["هُوَ"] * 12 + ["وَ"])
        _, lines, _ = fit_arabic_lines(
            draw, original, font_file(), max_width=250, max_lines=7
        )
        self.assertEqual(" ".join(lines), original)
        self.assertNotIn("وَ", lines)
        self.assertTrue(all(line.strip() for line in lines))

    def test_long_quran_ayah_uses_readable_fallback_without_dropping_words(self):
        image = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(image)
        # A long, complete Uthmani ayah (An-Nur 24:62) exercises the fallback
        # that the scheduled render previously lacked.
        original = (
            "إِنَّمَا الْمُؤْمِنُونَ الَّذِينَ آمَنُوا بِاللَّهِ وَرَسُولِهِ "
            "وَإِذَا كَانُوا مَعَهُ عَلَىٰ أَمْرٍ جَامِعٍ لَمْ يَذْهَبُوا "
            "حَتَّىٰ يَسْتَأْذِنُوهُ ۚ إِنَّ الَّذِينَ يَسْتَأْذِنُونَكَ "
            "أُولَٰئِكَ الَّذِينَ يُؤْمِنُونَ بِاللَّهِ وَرَسُولِهِ ۚ "
            "فَإِذَا اسْتَأْذَنُوكَ لِبَعْضِ شَأْنِهِمْ فَأْذَنْ لِمَنْ "
            "شِئْتَ مِنْهُمْ وَاسْتَغْفِرْ لَهُمُ اللَّهَ ۚ إِنَّ اللَّهَ "
            "غَفُورٌ رَحِيمٌ"
        )
        font, lines, line_height = fit_arabic_lines(draw, original, font_file())
        self.assertLessEqual(len(lines), 7)
        self.assertEqual(" ".join(lines), original)
        self.assertGreaterEqual(font.size, 28)
        self.assertGreater(line_height, font.size)

    def test_short_arabic_ayah_uses_larger_amiri_type(self):
        image = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(image)
        font, lines, _ = fit_arabic_lines(draw, "حم", font_file())
        self.assertEqual(lines, ["حم"])
        self.assertGreaterEqual(font.size, 80)

    def test_long_arabic_ayah_shrinks_to_stay_below_surah_title(self):
        image = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(image)
        long_ayah = (
            "إِنَّمَا الْمُؤْمِنُونَ الَّذِينَ آمَنُوا بِاللَّهِ وَرَسُولِهِ "
            "وَإِذَا كَانُوا مَعَهُ عَلَىٰ أَمْرٍ جَامِعٍ لَمْ يَذْهَبُوا "
            "حَتَّىٰ يَسْتَأْذِنُوهُ ۚ إِنَّ الَّذِينَ يَسْتَأْذِنُونَكَ "
            "أُولَٰئِكَ الَّذِينَ يُؤْمِنُونَ بِاللَّهِ وَرَسُولِهِ ۚ "
            "فَإِذَا اسْتَأْذَنُوكَ لِبَعْضِ شَأْنِهِمْ فَأْذَنْ لِمَنْ "
            "شِئْتَ مِنْهُمْ وَاسْتَغْفِرْ لَهُمُ اللَّهَ ۚ إِنَّ اللَّهَ "
            "غَفُورٌ رَحِيمٌ"
        )
        short_font, _, _ = fit_arabic_lines(draw, "حم", font_file())
        long_font, lines, line_height = fit_arabic_lines(draw, long_ayah, font_file())
        self.assertEqual(" ".join(lines), long_ayah)
        self.assertLess(long_font.size, short_font.size)
        self.assertLessEqual((len(lines) - 1) * line_height, 390)

    def test_long_ayah_is_split_into_ordered_complete_display_chunks(self):
        long_ayah = (
            "إِنَّمَا الْمُؤْمِنُونَ الَّذِينَ آمَنُوا بِاللَّهِ وَرَسُولِهِ "
            "وَإِذَا كَانُوا مَعَهُ عَلَىٰ أَمْرٍ جَامِعٍ لَمْ يَذْهَبُوا "
            "حَتَّىٰ يَسْتَأْذِنُوهُ ۚ إِنَّ الَّذِينَ يَسْتَأْذِنُونَكَ "
            "أُولَٰئِكَ الَّذِينَ يُؤْمِنُونَ بِاللَّهِ وَرَسُولِهِ ۚ "
            "فَإِذَا اسْتَأْذَنُوكَ لِبَعْضِ شَأْنِهِمْ فَأْذَنْ لِمَنْ "
            "شِئْتَ مِنْهُمْ وَاسْتَغْفِرْ لَهُمُ اللَّهَ ۚ إِنَّ اللَّهَ "
            "غَفُورٌ رَحِيمٌ"
        )
        english = "Indeed the believers are those who believe in Allah and His Messenger and when they are with him for a matter of collective concern they do not depart until they ask his permission."
        chunks = renderer.plan_ayah_display_chunks(
            {"arabic": long_ayah, "english": english}, font_file(), 24.0
        )
        self.assertGreater(len(chunks), 1)
        self.assertLessEqual(len(chunks), 6)
        self.assertEqual(" ".join(chunk["arabic"] for chunk in chunks), long_ayah)
        self.assertEqual(" ".join(chunk["english"] for chunk in chunks), english)
        self.assertTrue(all(chunk["arabic"].strip() and chunk["english"].strip()
                            for chunk in chunks))

    def test_audio_alignment_keeps_a_repeated_phrase_on_its_original_text(self):
        chunks = [
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
        ]
        # The reciter returns to words 1–4 before proceeding to words 5–6.
        heard = [
            [1, 100, 300, .9], [2, 300, 500, .9],
            [3, 500, 700, .9], [4, 700, 900, .9],
            [1, 900, 1100, .9], [2, 1100, 1300, .9],
            [3, 1300, 1500, .9], [4, 1500, 1700, .9],
            [5, 1700, 1900, .9], [6, 1900, 2100, .9],
        ]
        intervals = renderer.calculate_display_intervals_from_alignment(chunks, heard, 2.5)
        self.assertEqual(intervals[0], [(0.0, .5), (.9, 1.3)])
        self.assertEqual(intervals[1], [(.5, .9), (1.3, 1.7)])
        self.assertEqual(intervals[2], [(1.7, 2.5)])

    def test_audio_alignment_fails_closed_when_a_canonical_word_is_missing(self):
        chunks = [
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
        ]
        heard = [[1, 0, 200, .9], [2, 200, 400, .9], [4, 600, 800, .9]]
        self.assertIsNone(renderer.calculate_display_intervals_from_alignment(chunks, heard, 2.0))

    def test_audio_alignment_fails_closed_on_low_confidence(self):
        chunks = [
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
        ]
        heard = [[1, 0, 200, .9], [2, 200, 400, .9], [3, 400, 600, .2], [4, 600, 800, .9]]
        self.assertIsNone(renderer.calculate_display_intervals_from_alignment(chunks, heard, 2.0))

    def test_audio_alignment_fails_closed_on_out_of_order_canonical_words(self):
        chunks = [
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
            {"arabic": "كلمة كلمة", "english": "two words", "word_count": 2},
        ]
        # Every word is present, but the aligner has reordered words 2 and 3.
        heard = [[1, 0, 150, .9], [3, 150, 300, .9],
                 [2, 300, 450, .9], [4, 450, 600, .9]]
        self.assertIsNone(renderer.calculate_display_intervals_from_alignment(chunks, heard, 2.0))

    def test_standalone_waqf_marks_stay_attached_to_their_preceding_word(self):
        original = " ".join(
            ["كَلِمَةٌ"] * 18 + ["ۚ"] + ["كَلِمَةٌ"] * 18 + ["ۖ"] +
            ["كَلِمَةٌ"] * 18
        )
        chunks = renderer.plan_ayah_display_chunks(
            {"arabic": original, "english": " ".join(["word"] * 48)},
            font_file(), 30.0
        )
        displayed = [chunk["arabic"] for chunk in chunks]
        self.assertGreater(len(displayed), 1)
        self.assertEqual(" ".join(displayed), original)
        mark_tokens = ("ۚ", "ۖ", "ۗ", "ۘ", "ۙ", "ۛ", "ۜ")
        for chunk in displayed:
            first_token = chunk.split()[0]
            self.assertFalse(first_token and all(
                character in mark_tokens for character in first_token
            ))
        rendered = renderer.attach_waqf_marks_for_display(original)
        self.assertIn("كَلِمَةٌۚ", rendered)
        self.assertIn("كَلِمَةٌۖ", rendered)
        self.assertNotIn(" ۚ", rendered)
        self.assertNotIn(" ۖ", rendered)
        self.assertNotIn("\u200dۚ", rendered)
        self.assertNotIn("\u200dۖ", rendered)

    def test_ayah_number_is_shown_only_when_requested_for_display_chunk(self):
        verse = {"number": 21, "arabic": "آية طويلة", "english": "A long verse"}
        path = font_file()
        arabic_font = ImageFont.truetype(path, 56, layout_engine=ImageFont.Layout.RAQM)
        english_font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22
        )
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "chunk.png"
            with patch.object(renderer, "fit_arabic_lines",
                              return_value=(arabic_font, ["آية طويلة"], 72)), \
                 patch.object(renderer, "fit_translation_lines",
                              return_value=(english_font, ["A long verse"], 34)), \
                 patch.object(renderer, "draw_reference_ayah_medallion") as medallion:
                make_frame(
                    verse, 18, 0, output, path, "الكهف",
                    include_surah_header=False, show_ayah_number=False,
                )
                medallion.assert_not_called()
                make_frame(
                    verse, 18, 0, output, path, "الكهف",
                    include_surah_header=False, show_ayah_number=True,
                )
                medallion.assert_called_once()

    def test_short_ayah_keeps_single_unchanged_display(self):
        verse = {"arabic": "حم", "english": "Ha, Meem."}
        chunks = renderer.plan_ayah_display_chunks(verse, font_file(), 8.0)
        self.assertEqual(chunks, [verse])

    def test_reference_translation_wraps_into_four_centered_lines(self):
        image = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(image)
        original = (
            "Indeed, We have made whatever is on the earth adornment for it, "
            "that We may test them as to which of them is best in deeds."
        )
        _, lines, _ = fit_translation_lines(
            draw, original, "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            max_width=680, max_lines=8
        )
        self.assertEqual(len(lines), 4)
        self.assertEqual(" ".join(lines), original)

    def test_long_translation_is_fitted_without_dropping_words(self):
        image = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(image)
        original = " ".join(["translation"] * 30)
        font, lines, line_height = fit_translation_lines(
            draw, original, "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        )
        self.assertLessEqual(len(lines), 8)
        self.assertEqual(" ".join(lines), original)
        self.assertLessEqual(font.size, 32)
        self.assertGreaterEqual(line_height, 42)

    def test_long_translation_can_use_eight_readable_lines_without_dropping_words(self):
        image = Image.new("RGB", (1080, 1920))
        draw = ImageDraw.Draw(image)
        original = " ".join([f"word{i}" for i in range(72)])
        font, lines, line_height = fit_translation_lines(
            draw, original, "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            max_width=820, max_lines=8
        )
        self.assertLessEqual(len(lines), 8)
        self.assertEqual(" ".join(lines), original)
        self.assertGreaterEqual(font.size, 16)
        self.assertGreaterEqual(line_height, 30)
        self.assertLessEqual((len(lines) - 1) * line_height, 300)

    def test_every_surah_title_fits_between_open_reference_brackets(self):
        image = Image.new("RGBA", (1080, 1920))
        draw = ImageDraw.Draw(image)
        path = font_file()
        selected_names = []
        for surah_number in range(1, 115):
            title, font = renderer.fit_surah_title(draw, surah_number, path)
            selected_names.append(title)
            bounds = draw.textbbox((540, 520), title, font=font, anchor="mm",
                                   direction="rtl", language="ar")
            self.assertLessEqual(bounds[2] - bounds[0], 600, title)
            self.assertLessEqual(bounds[3] - bounds[1], 120, title)
            self.assertGreaterEqual(font.size, 48, title)
            self.assertLessEqual(font.size, 112, title)
        self.assertEqual(selected_names[17], f"سورة {renderer.SURAH_NAMES_TASHKEEL[17]}")
        self.assertTrue(all(name.startswith("سورة ") for name in selected_names))

    def test_surah_brackets_are_reduced_and_centered_to_balance_title(self):
        image = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
        renderer.draw_reference_surah_ornaments(image)
        alpha = image.getchannel("A")
        left = alpha.crop((138, 448, 270, 665)).getbbox()
        right = alpha.crop((810, 448, 942, 665)).getbbox()
        self.assertIsNotNone(left)
        self.assertIsNotNone(right)
        self.assertLessEqual(left[2] - left[0], 110)
        self.assertLessEqual(left[3] - left[1], 180)
        self.assertLessEqual(right[2] - right[0], 110)
        self.assertLessEqual(right[3] - right[1], 180)
        self.assertLessEqual(abs((left[0] + left[2]) / 2 - 76), 3)
        self.assertLessEqual(abs((right[0] + right[2]) / 2 - 56), 3)
        divider = alpha.crop((298, 650, 784, 730)).getbbox()
        self.assertIsNotNone(divider)
        self.assertLessEqual(divider[2] - divider[0], 400)
        self.assertLessEqual(divider[3] - divider[1], 66)

    def test_make_frame_matches_open_reference_without_panels(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "frame.png"
            make_frame(
                {"number": 5, "arabic": "وَالضُّحَىٰ وَاللَّيْلِ إِذَا سَجَىٰ",
                 "english": "By the morning brightness and by the night when it covers with darkness,"},
                93, 0, output, font_file(), renderer.SURAH_NAMES_TASHKEEL[92]
            )
            with Image.open(output) as frame:
                self.assertEqual(frame.size, (1080, 1920))
                self.assertEqual(frame.mode, "RGBA")
                # Outside text and ornament strokes, the overlay stays transparent:
                # no full-screen tint, rounded panel, or dark text backing is allowed.
                self.assertEqual(frame.getpixel((50, 350))[3], 0)
                self.assertEqual(frame.getpixel((500, 800))[3], 0)
                # The exact gold ornaments are extracted from the checked-in reference.
                alpha = frame.getchannel("A")
                self.assertIsNotNone(alpha.crop((138, 448, 270, 665)).getbbox())
                self.assertIsNotNone(alpha.crop((810, 448, 942, 665)).getbbox())
                self.assertIsNotNone(alpha.crop((298, 650, 784, 730)).getbbox())
                # The reference medallion moves down with the Arabic block.
                # Its extracted ornament must retain a near-full circular span;
                # a couple of surviving arcs are not an acceptable medallion.
                medallion_bounds = alpha.crop((103, 1006, 207, 1114)).getbbox()
                self.assertIsNotNone(medallion_bounds)
                self.assertGreaterEqual(medallion_bounds[2] - medallion_bounds[0], 70)
                self.assertGreaterEqual(medallion_bounds[3] - medallion_bounds[1], 70)
                # A complete ring must contribute gold pixels in every angular
                # sector; a crescent or two isolated arcs must fail this probe.
                medallion_alpha = alpha.crop((103, 1006, 207, 1114))
                ring_coverage = [0] * 16
                for y in range(medallion_alpha.height):
                    for x in range(medallion_alpha.width):
                        dx, dy = x - 52, y - 54
                        radius = math.hypot(dx, dy)
                        if 32 <= radius <= 53 and medallion_alpha.getpixel((x, y)) > 50:
                            angle = (math.atan2(dy, dx) + 2 * math.pi) % (2 * math.pi)
                            ring_coverage[int(angle * 16 / (2 * math.pi))] += 1
                self.assertTrue(all(count > 0 for count in ring_coverage), ring_coverage)
                arabic_alpha = alpha.crop((210, 760, 900, 1300))
                english_alpha = alpha.crop((180, 1100, 900, 1780))
                self.assertIsNotNone(arabic_alpha.getbbox())
                self.assertIsNotNone(english_alpha.getbbox())
                self.assertEqual(renderer.APPROVED_DESIGN_REFERENCE,
                                 Path("references/approved_quran_design.png"))
                self.assertIsNotNone(alpha.getbbox())

    def test_video_ayah_layer_can_omit_surah_header_so_opening_fade_is_real(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "ayah_without_header.png"
            make_frame(
                {"number": 1, "arabic": "الٓرۚ تِلْكَ آيَاتُ الْكِتَابِ",
                 "english": "These are the verses of the Book."},
                15, 0, output, font_file(), renderer.SURAH_NAMES_TASHKEEL[14],
                include_surah_header=False,
            )
            with Image.open(output) as frame:
                self.assertEqual(frame.mode, "RGBA")
                self.assertIsNone(frame.getchannel("A").crop((0, 360, 1080, 760)).getbbox())
                self.assertIsNotNone(frame.getchannel("A").crop((180, 900, 900, 1780)).getbbox())

    def test_intro_frame_uses_same_open_reference_without_old_closed_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output = root / "opening_title_overlay.png"
            selected = make_intro_frame(
                93, 5, 8, output, font_file(), SURAH_NAMES[92],
                cover_rotation_index=2,
            )
            self.assertEqual(selected, "open_gold_brackets")
            with Image.open(output) as frame:
                self.assertEqual(frame.size, (1080, 1920))
                self.assertEqual(frame.mode, "RGBA")
                self.assertEqual(frame.getpixel((540, 780))[3], 0,
                                 "Opening title layer must be transparent over the first ayah.")
                alpha = frame.getchannel("A")
                self.assertIsNotNone(alpha.crop((138, 448, 270, 665)).getbbox())
                self.assertIsNotNone(alpha.crop((810, 448, 942, 665)).getbbox())
                self.assertIsNotNone(alpha.crop((298, 650, 784, 730)).getbbox())
                self.assertIsNotNone(alpha.crop((300, 790, 780, 900)).getbbox(),
                                     "Multi-ayah openings should retain their ayah range.")
                self.assertIsNotNone(alpha.getbbox())

    def test_single_ayah_intro_does_not_duplicate_medallion_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "single_ayah_opening.png"
            make_intro_frame(
                18, 21, 21, output, font_file(), SURAH_NAMES[17],
            )
            with Image.open(output) as frame:
                alpha = frame.getchannel("A")
                self.assertIsNone(
                    alpha.crop((300, 790, 780, 900)).getbbox(),
                    "A single ayah is already numbered by its gold medallion.",
                )

    def test_approved_reference_medallion_crop_uses_renderer_coordinates(self):
        with Image.open(renderer.APPROVED_DESIGN_REFERENCE) as source:
            reference = ImageOps.fit(
                source.convert("RGB"), (1080, 1920),
                method=Image.Resampling.LANCZOS
            )
            crop = reference.crop(renderer.REFERENCE_AYAH_MEDALLION_BOX)
        self.assertEqual(crop.size, (104, 108))
        self.assertEqual(renderer.REFERENCE_AYAH_MEDALLION_BOX, (103, 860, 207, 968))
        self.assertEqual(renderer.APPROVED_DESIGN_REFERENCE,
                         Path("references/approved_quran_design.png"))

    def test_vocalized_surah_catalog_has_all_114_chapters(self):
        self.assertEqual(len(renderer.SURAH_NAMES_TASHKEEL), 114)
        self.assertEqual(renderer.SURAH_NAMES_TASHKEEL[0], "الْفَاتِحَةِ")
        self.assertEqual(renderer.SURAH_NAMES_TASHKEEL[111], "الْإِخْلَاصِ")

    # Covers both scheduled multi-video batches and isolated user requests.
    def fixtures(self, root: Path):
        passages, items = [], []
        for surah, start in ((19, 81), (88, 21)):
            cid = f"quran_s{surah:03d}_{start:03d}_{start+2:03d}"
            audio_dir = root / "audio" / cid
            audio_dir.mkdir(parents=True)
            (audio_dir / "passage.mp3").write_bytes(b"placeholder")
            processed_dir = audio_dir / "processed"
            processed_dir.mkdir()
            processed_audio_files = {}
            for n in range(start, start + 3):
                (audio_dir / f"{surah:03d}_{n:03d}.mp3").write_bytes(b"whole ayah")
                processed = processed_dir / f"{surah:03d}_{n:03d}.mp3"
                processed.write_bytes(b"edge-silence-checked whole ayah")
                processed_audio_files[str(n)] = str(processed)
            passages.append({
                "candidate_id": cid, "surah_number": surah,
                "verses": [
                    {"ayah": n, "arabic_uthmani": f"نص الآية {n}",
                     "english_saheeh_international": f"Verse {n}"}
                    for n in range(start, start + 3)
                ],
            })
            items.append({
                "candidate_id": cid, "status": "audio_prepared_requires_review",
                "duration_seconds": 28.0,
                "requested_verses": list(range(start, start + 3)),
                "selected_verses": list(range(start, start + 3)),
                "audio_file": str(audio_dir / "passage.mp3"),
                "processed_audio_files": processed_audio_files,
            })
        batch = {"batch_status": "review_candidates_only", "passages": passages}
        report = {"rendering_allowed": False, "telegram_delivery": False,
                  "auto_publish": False, "items": items}
        batch_path, report_path = root / "batch.json", root / "report.json"
        batch_path.write_text(json.dumps(batch), encoding="utf-8")
        report_path.write_text(json.dumps(report), encoding="utf-8")
        return batch_path, report_path

    @patch("render_quran_review_previews.download_background", side_effect=lambda url, dest: dest.write_bytes(b"x" * 100001))
    @patch("render_quran_review_previews.subprocess.check_output", return_value='{"format":{"duration":"25.0"},"streams":[{"codec_name":"h264"}]}')
    @patch("render_quran_review_previews.probe", return_value={
        "duration_seconds": 28.0, "width": 1080, "height": 1920,
        "video_codec": "h264", "audio_codec": "mp3",
    })
    @patch("render_quran_review_previews.make_frame")
    @patch("render_quran_review_previews.make_intro_frame")
    @patch("render_quran_review_previews.subprocess.run")
    @patch("render_quran_review_previews.font_file", return_value="/tmp/font.ttf")
    @patch("render_quran_review_previews.audio_duration_seconds", return_value=25.0)
    @patch("render_quran_review_previews.load_approved_backgrounds", return_value=[
        {"id": "pexels-mountain-bridge-5903759", "direct_video_url": "https://videos.pexels.com/video-files/test-1.mp4", "duration_seconds": 25.0, "background_type": "moving_video", "tags": ["mountain"]},
        {"id": "pexels-river-forest-test", "direct_video_url": "https://videos.pexels.com/video-files/test-2.mp4", "duration_seconds": 25.0, "background_type": "moving_video", "tags": ["river"]},
        {"id": "pexels-sunset-sky-35477402", "direct_video_url": "https://videos.pexels.com/video-files/test-3.mp4", "duration_seconds": 25.0, "background_type": "moving_video", "tags": ["sunset"]},
    ])
    @patch("render_quran_review_previews.load_approved_photo_backgrounds", return_value=[])
    def test_unfittable_yasser_passage_is_deferred_and_next_candidate_is_rendered(
        self, _photos, _moving_backgrounds, _audio_duration, _font, run, make_intro_frame, make_frame, _probe, _check_output, _download
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch, report = self.fixtures(root)
            batch_data = json.loads(batch.read_text(encoding="utf-8"))
            report_data = json.loads(report.read_text(encoding="utf-8"))
            for item in report_data["items"]:
                item.update({
                    "selected_reciter": "Yasser Al-Dosari",
                    "semantic_boundary_id": "reviewed-test-boundary",
                    "semantic_boundary_manifest_version": 1,
                })
            report.write_text(json.dumps(report_data), encoding="utf-8")
            with patch(
                "render_quran_review_previews.calculate_semantic_video_maxrate_kbps",
                side_effect=[
                    RuntimeError("Full semantic passage cannot fit Telegram's 50 MiB upload limit; refusing to split or truncate it."),
                    1200,
                ],
            ):
                result = render(
                    batch, report, root / "out", minimum_previews=1,
                    visual_history_path=root / "empty_visual_history.json",
                )
            self.assertEqual(result["preview_count"], 1)
            self.assertEqual(len(result["deferred_candidates"]), 1)
            deferred = result["deferred_candidates"][0]
            self.assertEqual(deferred["status"], "deferred_yasser_telegram_size_limit")
            self.assertEqual(deferred["verses"], [81, 82, 83])
            self.assertEqual(result["items"][0]["surah_number"], 88)
            self.assertEqual(result["items"][0]["verses"], [21, 22, 23])

    @patch("render_quran_review_previews.download_background", side_effect=lambda url, dest: dest.write_bytes(b"x" * 100001))
    @patch("render_quran_review_previews.subprocess.check_output", return_value='{"format":{"duration":"25.0"},"streams":[{"codec_name":"h264"}]}')
    @patch("render_quran_review_previews.probe", return_value={
        "duration_seconds": 28.0, "width": 1080, "height": 1920,
        "video_codec": "h264", "audio_codec": "mp3",
    })
    @patch("render_quran_review_previews.make_frame")
    @patch("render_quran_review_previews.make_intro_frame")
    @patch("render_quran_review_previews.subprocess.run")
    @patch("render_quran_review_previews.font_file", return_value="/tmp/font.ttf")
    @patch("render_quran_review_previews.audio_duration_seconds", return_value=25.0)
    @patch("render_quran_review_previews.load_approved_backgrounds", return_value=[
        {"id": "pexels-mountain-bridge-5903759", "direct_video_url": "https://videos.pexels.com/video-files/test-1.mp4", "duration_seconds": 25.0, "background_type": "moving_video", "tags": ["mountain"]},
        {"id": "pexels-river-forest-test", "direct_video_url": "https://videos.pexels.com/video-files/test-2.mp4", "duration_seconds": 25.0, "background_type": "moving_video", "tags": ["river"]},
        {"id": "pexels-sunset-sky-35477402", "direct_video_url": "https://videos.pexels.com/video-files/test-3.mp4", "duration_seconds": 25.0, "background_type": "moving_video", "tags": ["sunset"]},
    ])
    @patch("render_quran_review_previews.load_approved_photo_backgrounds", return_value=[])
    def test_renders_multiple_complete_distinct_review_previews(
        self, _photos, _moving_backgrounds, _audio_duration, _font, run, make_intro_frame, make_frame, _probe, _check_output, _download
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch, report = self.fixtures(root)
            result = render(batch, report, root / "out", background_rotation_index=2, visual_history_path=root / "empty_visual_history.json")
            self.assertEqual(result["preview_count"], 2)
            self.assertEqual([x["background"]["id"] for x in result["items"]], [
                "pexels-sunset-sky-35477402", "pexels-mountain-bridge-5903759"
            ])
            first_sequence = [x["id"] for x in result["items"][0]["background_sequence"]]
            self.assertEqual(len(first_sequence), 3)
            self.assertEqual(len(set(first_sequence)), 3)
            self.assertEqual(first_sequence[0], "pexels-sunset-sky-35477402")
            self.assertEqual(
                [x["duration_seconds"] for x in result["items"][0]["background_sequence"]],
                [25.0, 25.0, 25.0],
            )
            self.assertEqual(result["background_rotation_start_index"], 2)
            self.assertEqual([x["cover_template_id"] for x in result["items"]], ["open_gold_brackets", "open_gold_brackets"])
            self.assertEqual({x["surah_number"] for x in result["items"]}, {19, 88})
            self.assertTrue(all(x["review_only"] for x in result["items"]))
            self.assertTrue(all(x["audio_codec"] == "mp3" for x in result["items"]))
            self.assertFalse(result["production_approved"])
            self.assertFalse(result["telegram_delivery"])
            self.assertFalse(result["auto_publish"])
            self.assertEqual(make_frame.call_count, 6)
            self.assertEqual(make_intro_frame.call_count, 2)
            self.assertEqual(make_intro_frame.call_args_list[0].args[:3], (19, 81, 83))
            first_render_command = next(
                call.args[0] for call in run.call_args_list
                if "-loop" in call.args[0]
            )
            filter_text = " ".join(first_render_command)
            self.assertIn("[bg][2:v]overlay=0:0:enable='(gte(t,0.000000)*lt(t,25.000000))'", filter_text)
            self.assertIn("[3:v]format=rgba,fade=t=out:st=0.4:d=0.8:alpha=1[intro]", filter_text)
            self.assertIn("[ayah_display_0][intro]overlay=0:0:format=auto[v]", filter_text)
            self.assertNotIn("enable='lt(t,0.6)'", filter_text)
            self.assertLess(filter_text.index("[bg][2:v]overlay"), filter_text.index("[ayah_display_0][intro]overlay"))
            opening = result["opening_title_overlay"]
            self.assertEqual(opening["duration_seconds"], 1.2)
            self.assertTrue(opening["background_is_transparent"])
            self.assertEqual(opening["fade_seconds"], 0.8)
            self.assertAlmostEqual(opening["fade_start_seconds"], 0.4)
            self.assertEqual(opening["ayah_visible_from_seconds"], 0)
            self.assertEqual(opening["audio_starts_at_seconds"], 0)
            self.assertEqual(opening["transition"], "transparent_title_overlay_fades_over_first_ayah")
            self.assertIn("-crf 23", " ".join(first_render_command))
            self.assertIn("-maxrate 6M", " ".join(first_render_command))
            self.assertIn("-bufsize 12M", " ".join(first_render_command))
            self.assertEqual(SURAH_NAMES[18], "مريم")
            self.assertEqual(SURAH_NAMES[87], "الغاشية")
            self.assertEqual(SURAH_NAMES[110], "المسد")
            self.assertEqual(make_frame.call_args_list[0].args[-1], renderer.SURAH_NAMES_TASHKEEL[18])
            self.assertEqual(make_frame.call_args_list[3].args[-1], renderer.SURAH_NAMES_TASHKEEL[87])
            self.assertTrue(all(call.kwargs.get("include_surah_header") is False
                                for call in make_frame.call_args_list))
            self.assertGreaterEqual(run.call_count, 8)
            self.assertTrue(any("-stream_loop" in call.args[0] for call in run.call_args_list))
            self.assertTrue(any("processed" in " ".join(call.args[0]) for call in run.call_args_list))
            report_data = json.loads((root / "out" / "preview_report.json").read_text(encoding="utf-8"))
            self.assertEqual(report_data["background_type"], "mixed_moving_video_and_photo")

    @patch("render_quran_review_previews.download_background", side_effect=lambda url, dest: dest.write_bytes(b"x" * 100001))
    @patch("render_quran_review_previews.subprocess.check_output", return_value='{"format":{"duration":"25.0"},"streams":[{"codec_name":"h264","width":1080,"height":1920}]}')
    @patch("render_quran_review_previews.probe", return_value={
        "duration_seconds": 49.737, "width": 1080, "height": 1920,
        "video_codec": "h264", "audio_codec": "mp3",
    })
    @patch("render_quran_review_previews.make_frame")
    @patch("render_quran_review_previews.make_intro_frame")
    @patch("render_quran_review_previews.subprocess.run")
    @patch("render_quran_review_previews.font_file", return_value="/tmp/font.ttf")
    @patch("render_quran_review_previews.load_approved_photo_backgrounds", return_value=[])
    def test_allows_complete_ayah_part_extension_up_to_60_seconds(
        self, _photos, _font, _run, _intro, _frame, _probe, _check, _download
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch, report = self.fixtures(root)
            batch_data = json.loads(batch.read_text(encoding="utf-8"))
            report_data = json.loads(report.read_text(encoding="utf-8"))
            batch_data["passages"] = batch_data["passages"][:1]
            report_data["items"] = report_data["items"][:1]
            report_data["items"][0]["selected_verses"] = [81, 82]
            report_data["items"][0]["duration_seconds"] = 49.737
            batch.write_text(json.dumps(batch_data), encoding="utf-8")
            report.write_text(json.dumps(report_data), encoding="utf-8")
            result = render(batch, report, root / "out", minimum_previews=1)
            self.assertEqual(result["preview_count"], 1)
            self.assertEqual(result["items"][0]["duration_seconds"], 49.737)
            self.assertFalse(result["production_approved"])
            self.assertFalse(result["telegram_delivery"])
            self.assertFalse(result["auto_publish"])

    @patch("render_quran_review_previews.download_background", side_effect=lambda url, dest: dest.write_bytes(b"x" * 100001))
    @patch("render_quran_review_previews.subprocess.check_output", return_value='{"format":{"duration":"25.0"},"streams":[{"codec_name":"h264","width":1080,"height":1920}]}')
    @patch("render_quran_review_previews.probe", return_value={
        "duration_seconds": 31.9, "width": 1080, "height": 1920,
        "video_codec": "h264", "audio_codec": "mp3",
    })
    @patch("render_quran_review_previews.make_frame")
    @patch("render_quran_review_previews.make_intro_frame")
    @patch("render_quran_review_previews.subprocess.run")
    @patch("render_quran_review_previews.font_file", return_value="/tmp/font.ttf")
    @patch("render_quran_review_previews.load_approved_photo_backgrounds", return_value=[])
    def test_renders_selected_contiguous_prefix_when_later_ayahs_are_deferred(
        self, _photos, _font, _run, make_intro_frame, make_frame, _probe, _check, _download
    ):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch, report = self.fixtures(root)
            data = json.loads(report.read_text(encoding="utf-8"))
            data["items"] = data["items"][:1]
            data["items"][0]["selected_verses"] = [81, 82]
            data["items"][0]["requested_verses"] = [81, 82, 83]
            data["items"][0]["remaining_verses"] = [83]
            report.write_text(json.dumps(data), encoding="utf-8")
            batch_data = json.loads(batch.read_text(encoding="utf-8"))
            batch_data["passages"] = batch_data["passages"][:1]
            batch.write_text(json.dumps(batch_data), encoding="utf-8")
            result = render(batch, report, root / "out", minimum_previews=1)
            self.assertEqual(result["preview_count"], 1)
            self.assertEqual(result["items"][0]["verses"], [81, 82])
            self.assertEqual(make_frame.call_count, 2)
            self.assertEqual(make_intro_frame.call_args.args[:3], (19, 81, 82))

    @patch("render_quran_review_previews.font_file", return_value="/tmp/font.ttf")
    @patch("render_quran_review_previews.download_background", side_effect=lambda url, dest: dest.write_bytes(b"x" * 100001))
    @patch("render_quran_review_previews.subprocess.check_output", return_value='{"format":{"duration":"25.0"},"streams":[{"codec_name":"h264","width":1080,"height":1920}]}')
    def test_rejects_non_prefix_audio_verse_selection_before_rendering(self, _check, _download, _font):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch, report = self.fixtures(root)
            data = json.loads(report.read_text(encoding="utf-8"))
            data["items"][0]["selected_verses"] = [81, 83]
            report.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "contiguous requested slice"):
                render(batch, report, root / "out")

    @patch("render_quran_review_previews.subprocess.check_output", return_value=json.dumps({
        "format": {"duration": "45.000"},
        "streams": [
            {"codec_name": "h264", "width": 1080, "height": 1920},
            {"codec_name": "mp3"}
        ],
    }))
    def test_probe_accepts_video_at_45_second_maximum(self, _check):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preview.mp4"
            path.write_bytes(b"video")
            info = probe(path)
            self.assertEqual(info["duration_seconds"], 45.0)

    @patch("render_quran_review_previews.subprocess.check_output", return_value=json.dumps({
        "format": {"duration": "60.001"},
        "streams": [
            {"codec_name": "h264", "width": 1080, "height": 1920},
            {"codec_name": "mp3"}
        ],
    }))
    def test_probe_rejects_video_over_60_seconds(self, _check):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preview.mp4"
            path.write_bytes(b"video")
            with self.assertRaisesRegex(RuntimeError, "exceeds the absolute 60-second maximum"):
                probe(path)


    @patch("render_quran_review_previews.download_background", side_effect=lambda url, dest: dest.write_bytes(b"x" * 100001))
    @patch("render_quran_review_previews.subprocess.check_output", return_value='{"format":{"duration":"25.0"},"streams":[{"codec_name":"h264"}]}')
    @patch("render_quran_review_previews.probe", return_value={
        "duration_seconds": 82.0, "width": 360, "height": 640,
        "video_codec": "h264", "audio_codec": "mp3",
    })
    @patch("render_quran_review_previews.make_frame")
    @patch("render_quran_review_previews.make_intro_frame")
    @patch("render_quran_review_previews.subprocess.run")
    @patch("render_quran_review_previews.font_file", return_value="/tmp/font.ttf")
    @patch("render_quran_review_previews.audio_duration_seconds", return_value=25.0)
    @patch("render_quran_review_previews.load_approved_backgrounds", return_value=[
        {"id": "replay-test-background", "direct_video_url": "https://videos.pexels.com/video-files/test.mp4",
         "duration_seconds": 25.0, "background_type": "moving_video", "tags": ["nature"]},
    ])
    @patch("render_quran_review_previews.load_approved_photo_backgrounds", return_value=[])
    @patch("render_quran_review_previews.create_lightweight_replay_preview", side_effect=lambda source, dest: dest.write_bytes(b"compact-preview"))
    @patch("render_quran_review_previews.calculate_semantic_video_maxrate_kbps", return_value=1200)
    def test_renders_complete_yasser_short_surah_replay_over_60_seconds(
        self, _lightweight, _bitrate, _photos, _moving_backgrounds, _audio_duration, _font,
        run, make_intro_frame, make_frame, _probe, _check_output, _download
    ):
        from build_yasser_short_surah_replay import (
            REPLAY_MODE, REPLAY_ALLOWLIST_VERSION,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            verses = []
            processed = {}
            for number in range(1, 6):
                audio = root / f"97-{number}.mp3"
                audio.write_bytes(b"whole ayah")
                processed[str(number)] = str(audio)
                verses.append({
                    "ayah": number,
                    "arabic_uthmani": f"نص الآية {number}",
                    "english_saheeh_international": f"Verse {number}",
                })
            candidate = {
                "candidate_id": "yasser_short_replay_s097_v1",
                "surah_number": 97,
                "expected_ayah_count": 5,
                "replay_mode": REPLAY_MODE,
                "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                "verses": verses,
            }
            batch = {
                "batch_status": "review_candidates_only",
                "batch_mode": REPLAY_MODE,
                "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                "passages": [candidate],
            }
            audio_report = {
                "rendering_allowed": False,
                "telegram_delivery": False,
                "auto_publish": False,
                "items": [{
                    "candidate_id": candidate["candidate_id"],
                    "source_candidate_id": candidate["candidate_id"],
                    "status": "audio_prepared_requires_review",
                    "requested_verses": [1, 2, 3, 4, 5],
                    "selected_verses": [1, 2, 3, 4, 5],
                    "duration_seconds": 82.0,
                    "audio_file": str(root / "surah.mp3"),
                    "processed_audio_files": processed,
                    "selected_reciter": "Yasser Al-Dosari",
                    "replay_mode": REPLAY_MODE,
                    "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                }],
            }
            audio_report["items"][0]["audio_file"] = str(root / "surah.mp3")
            Path(audio_report["items"][0]["audio_file"]).write_bytes(b"whole surah audio")

            second_verses = []
            second_processed = {}
            for number in range(1, 9):
                audio = root / f"99-{number}.mp3"
                audio.write_bytes(b"whole ayah")
                second_processed[str(number)] = str(audio)
                second_verses.append({
                    "ayah": number,
                    "arabic_uthmani": f"نص الزلزلة {number}",
                    "english_saheeh_international": f"Az-Zalzalah verse {number}",
                })
            second_candidate = {
                "candidate_id": "yasser_short_replay_s099_v1",
                "surah_number": 99,
                "expected_ayah_count": 8,
                "replay_mode": REPLAY_MODE,
                "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
                "verses": second_verses,
            }
            batch["passages"].append(second_candidate)
            second_audio_file = root / "surah-99.mp3"
            second_audio_file.write_bytes(b"whole surah audio")
            audio_report["items"].append({
                "candidate_id": second_candidate["candidate_id"],
                "source_candidate_id": second_candidate["candidate_id"],
                "status": "audio_prepared_requires_review",
                "requested_verses": list(range(1, 9)),
                "selected_verses": list(range(1, 9)),
                "duration_seconds": 82.0,
                "audio_file": str(second_audio_file),
                "processed_audio_files": second_processed,
                "selected_reciter": "Yasser Al-Dosari",
                "replay_mode": REPLAY_MODE,
                "replay_allowlist_version": REPLAY_ALLOWLIST_VERSION,
            })
            batch_path, report_path = root / "batch.json", root / "audio.json"
            batch_path.write_text(json.dumps(batch), encoding="utf-8")
            report_path.write_text(json.dumps(audio_report), encoding="utf-8")
            result = render(
                batch_path, report_path, root / "preview",
                minimum_previews=1,
                visual_history_path=root / "empty_visual_history.json",
            )
            # Replay mode must render every eligible candidate, even when the
            # normal scheduled-slot minimum has already been met.
            self.assertEqual(result["preview_count"], 2)
            self.assertEqual([item["surah_number"] for item in result["items"]], [97, 99])
            preview = result["items"][0]
            self.assertEqual(preview["verses"], [1, 2, 3, 4, 5])
            self.assertEqual(preview["replay_mode"], REPLAY_MODE)
            self.assertEqual(preview["replay_allowlist_version"], REPLAY_ALLOWLIST_VERSION)
            self.assertEqual(preview["duration_seconds"], 82.0)
            self.assertEqual((preview["width"], preview["height"]), (360, 640))
            self.assertTrue(preview["file"].endswith("_LIGHT_REVIEW.mp4"))
            self.assertTrue(preview["review_only"])
            self.assertFalse(preview["telegram_delivery"])
            self.assertFalse(preview["auto_publish"])


    @patch("render_quran_review_previews.subprocess.run")
    def test_lightweight_replay_preview_preserves_audio_and_scales_to_360x640(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "full.mp4"
            destination = Path(tmp) / "light.mp4"
            source.write_bytes(b"full")
            def create_output(command, check):
                Path(command[-1]).write_bytes(b"compact")
            run.side_effect = create_output
            renderer.create_lightweight_replay_preview(source, destination)
            command = run.call_args.args[0]
            self.assertIn("scale=360:640:flags=lanczos,setsar=1", command)
            self.assertIn("copy", command)
            self.assertIn("0:a:0", command)
            self.assertTrue(destination.is_file())

    @patch("render_quran_review_previews.subprocess.check_output", return_value=json.dumps({
        "format": {"duration": "72.5"},
        "streams": [
            {"codec_name": "h264", "width": 1080, "height": 1920},
            {"codec_name": "mp3"}
        ],
    }))
    def test_probe_accepts_long_video_only_with_reviewed_semantic_passage_flag(self, _check):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preview.mp4"
            path.write_bytes(b"video")
            info = probe(path, allow_long_semantic_passage=True)
            self.assertEqual(info["duration_seconds"], 72.5)

    @patch("render_quran_review_previews.subprocess.check_output", return_value=json.dumps({
        "format": {"duration": "46.733"},
        "streams": [
            {"codec_name": "h264", "width": 1080, "height": 1920},
            {"codec_name": "mp3"}
        ],
    }))
    def test_probe_accepts_exceptional_single_ayah_length_below_60_seconds(self, _check):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preview.mp4"
            path.write_bytes(b"video")
            info = probe(path)
            self.assertEqual(info["duration_seconds"], 46.733)

    @patch("render_quran_review_previews.subprocess.check_output", return_value=json.dumps({
        "format": {"duration": "24.5"},
        "streams": [
            {"codec_name": "h264", "width": 720, "height": 1280},
            {"codec_name": "mp3"}
        ],
    }))
    def test_probe_rejects_non_vertical_video(self, _check):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "preview.mp4"
            path.write_bytes(b"video")
            with self.assertRaisesRegex(RuntimeError, "not 1080x1920"):
                probe(path)


    @patch("render_quran_review_previews.subprocess.run")
    def test_scene_assembly_cuts_at_ayah_boundaries_and_stream_copies_original_audio(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            segments = [root / "ayah-1.mp4", root / "ayah-2.mp4"]
            audio_files = [root / "ayah-1.mp3", root / "ayah-2.mp3"]
            for path in segments + audio_files:
                path.write_bytes(b"media")
            concat = root / "segments.txt"
            output = root / "review.mp4"
            result = renderer.assemble_review_segments(segments, audio_files, concat, output, root)
            commands = [call.args[0] for call in run.call_args_list]
            video_command, audio_command, mux_command = commands
            self.assertIn(str(concat), video_command)
            self.assertIn("-an", video_command)
            self.assertIn("copy", video_command)
            self.assertIn(str(root / "audio_segments.txt"), audio_command)
            self.assertIn("copy", audio_command)
            self.assertIn("-shortest", mux_command)
            self.assertIn("-c:a", mux_command)
            self.assertIn("copy", mux_command)
            self.assertFalse(result["audio_reencoded"])
            self.assertEqual(result["transition"], "synchronized_hard_cut_at_ayah_boundary")
            self.assertEqual(result["transition_seconds"], 0.0)
            self.assertFalse(result["ayah_text_overlap"])
            self.assertFalse(result["crossfade_audio_offset"])
            self.assertEqual(len((root / "segments.txt").read_text(encoding="utf-8").splitlines()), 2)
            self.assertEqual(len((root / "audio_segments.txt").read_text(encoding="utf-8").splitlines()), 2)

    def test_recent_visual_selection_avoids_recent_assets_and_categories(self):
        backgrounds = [
            {"id": "recent", "tags": ["sea"]},
            {"id": "same-category", "tags": ["sea", "nature"]},
            {"id": "fresh", "tags": ["forest"]},
        ]
        chosen = renderer.choose_first_background(backgrounds, 0, {"recent"}, {"sea"})
        self.assertEqual(chosen["id"], "fresh")

    def test_ayah_background_avoids_recently_delivered_ids(self):
        backgrounds = [
            {"id": "recent", "background_type": "moving_video", "duration_seconds": 30.0, "tags": ["sea"]},
            {"id": "fresh", "background_type": "moving_video", "duration_seconds": 30.0, "tags": ["forest"]},
        ]
        chosen = renderer.choose_background_for_ayah(
            backgrounds, 10.0, set(), set(), {"recent"}
        )
        self.assertEqual(chosen["id"], "fresh")

    def test_background_sequence_preserves_full_rotation_order_after_fresh_start(self):
        backgrounds = [
            {"id": "one", "tags": ["sea"]},
            {"id": "two", "tags": ["forest"]},
            {"id": "three", "tags": ["mosque"]},
        ]
        sequence = renderer.build_background_sequence(backgrounds, 1, {"two"}, {"forest"})
        self.assertEqual([item["id"] for item in sequence], ["three", "two", "one"])

    def test_first_background_rotation_includes_photo_and_video_assets(self):
        backgrounds = [
            {"id": "photo", "background_type": "photo", "tags": ["nature"]},
            {"id": "moving", "background_type": "moving_video", "tags": ["mosque"]},
        ]
        self.assertEqual(renderer.choose_first_background(backgrounds, 0, set(), set())["id"], "photo")
        self.assertEqual(renderer.choose_first_background(backgrounds, 1, set(), set())["id"], "moving")

    def test_ayah_background_selection_respects_full_catalog_rotation(self):
        backgrounds = [
            {"id": "photo", "background_type": "photo", "duration_seconds": None},
            {"id": "moving", "background_type": "moving_video", "duration_seconds": 25.0},
        ]
        self.assertEqual(renderer.choose_background_for_ayah(backgrounds, 16.98, set())["id"], "photo")
        self.assertEqual(renderer.choose_background_for_ayah(backgrounds[1:] + backgrounds[:1], 16.98, set())["id"], "moving")

    def test_category_aware_ayah_selection_prefers_a_different_scene_family(self):
        backgrounds = [
            {"id": "mosque", "tags": ["mosque"], "duration_seconds": 30.0},
            {"id": "forest", "tags": ["forest"], "duration_seconds": 30.0},
        ]
        chosen = renderer.choose_background_for_ayah(backgrounds, 10.0, set(), {"mosque"})
        self.assertEqual(chosen["id"], "forest")

    def test_background_selection_preserves_rotation_when_clip_is_long_enough(self):
        backgrounds = [
            {"id": "scheduled", "duration_seconds": 12.0},
            {"id": "longer", "duration_seconds": 30.0},
            {"id": "longest", "duration_seconds": 45.0},
        ]
        chosen = renderer.choose_background_for_ayah(backgrounds, 10.0, set())
        self.assertEqual(chosen["id"], "scheduled")

    def test_background_selection_chooses_next_suitable_clip_for_long_ayah(self):
        backgrounds = [
            {"id": "scheduled", "duration_seconds": 8.0},
            {"id": "medium", "duration_seconds": 18.0},
            {"id": "longest", "duration_seconds": 45.0},
        ]
        chosen = renderer.choose_background_for_ayah(backgrounds, 20.0, set())
        self.assertEqual(chosen["id"], "longest")

    def test_background_selection_uses_longest_fallback_when_no_clip_is_long_enough(self):
        backgrounds = [
            {"id": "scheduled", "duration_seconds": 8.0},
            {"id": "medium", "duration_seconds": 18.0},
        ]
        chosen = renderer.choose_background_for_ayah(backgrounds, 60.0, set())
        self.assertEqual(chosen["id"], "medium")

    def test_background_selection_avoids_reuse_until_all_clips_are_used(self):
        backgrounds = [
            {"id": "first", "duration_seconds": 12.0},
            {"id": "second", "duration_seconds": 30.0},
        ]
        chosen = renderer.choose_background_for_ayah(backgrounds, 10.0, {"first"})
        self.assertEqual(chosen["id"], "second")

    def test_photo_background_can_cover_an_ayah_longer_than_every_video_clip(self):
        backgrounds = [
            {"id": "short-video", "duration_seconds": 8.0, "background_type": "moving_video"},
            {"id": "photo", "duration_seconds": None, "background_type": "photo"},
        ]
        chosen = renderer.choose_background_for_ayah(backgrounds, 60.0, set())
        self.assertEqual(chosen["id"], "photo")


    @patch("render_quran_review_previews.subprocess.check_output", return_value="12.500")
    def test_audio_duration_is_measured_with_ffprobe(self, _check):
        self.assertEqual(renderer.audio_duration_seconds(Path("ayah.mp3")), 12.5)

    @patch("render_quran_review_previews.subprocess.check_output", side_effect=renderer.subprocess.CalledProcessError(1, "ffprobe"))
    def test_audio_duration_probe_failure_is_a_safe_zero_fallback(self, _check):
        self.assertEqual(renderer.audio_duration_seconds(Path("ayah.mp3")), 0.0)


if __name__ == "__main__":
    unittest.main()

