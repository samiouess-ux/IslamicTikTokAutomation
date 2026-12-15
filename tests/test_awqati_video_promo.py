from pathlib import Path

from PIL import Image

from src.awqati_video_promo import create_awqati_overlay


def test_awqati_overlay_is_vertical_transparent_navy_gold_footer(tmp_path):
    output = create_awqati_overlay(tmp_path / "awqati.png")
    assert output.is_file()
    with Image.open(output) as image:
        assert image.mode == "RGBA"
        assert image.size == (1080, 1920)
        assert image.getpixel((10, 10))[3] == 0
        # Banner center is opaque navy, with the Quran frame outside it unchanged.
        assert image.getpixel((540, 1750))[3] > 200
        assert image.getpixel((10, 1900))[3] == 0


def test_awqati_footer_helper_does_not_touch_video_without_explicit_call():
    # Integration is gated by the renderer's --awqati-promo opt-in flag.
    from inspect import signature
    from src.render_quran_review_previews import render

    assert signature(render).parameters["awqati_promo"].default is False
