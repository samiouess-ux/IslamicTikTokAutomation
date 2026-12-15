from pathlib import Path

from PIL import Image

from src.awqati_video_promo import create_awqati_overlay


def test_awqati_overlay_uses_committed_artwork_on_transparent_vertical_canvas(tmp_path):
    output = create_awqati_overlay(tmp_path / "awqati.png")
    assert output.is_file()
    with Image.open(output) as image:
        assert image.mode == "RGBA"
        assert image.size == (1080, 1920)
        assert image.getpixel((10, 10))[3] == 0
        alpha = image.getchannel("A")
        bbox = alpha.getbbox()
        assert bbox is not None
        assert bbox[1] > 1200
        assert bbox[3] <= 1920


def test_awqati_footer_helper_does_not_touch_video_without_explicit_call():
    from inspect import signature
    from src.render_quran_review_previews import render

    assert signature(render).parameters["awqati_promo"].default is False
