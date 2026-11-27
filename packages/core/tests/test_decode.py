import pytest
import pyvips
from kestrel_core.decode import decode


def make_jpeg(path, width, height, orientation=None):
    """Left half white, right half black, so rotation is visible in the pixels."""
    left = pyvips.Image.black(width // 2, height) + 255
    image = left.join(pyvips.Image.black(width - width // 2, height), "horizontal").cast("uchar")
    image = image.bandjoin([image, image]).copy(interpretation="srgb")
    if orientation:
        image.set_type(pyvips.GValue.gint_type, "orientation", orientation)
    image.write_to_file(str(path))
    return path


def test_shrinks_to_long_edge_and_reports_scale(tmp_path):
    pixels, scale = decode(make_jpeg(tmp_path / "a.jpg", 800, 400), 200)
    assert pixels.shape == (100, 200, 3)
    assert pixels.dtype == "uint8"
    assert scale == pytest.approx(4.0)


def test_never_upscales(tmp_path):
    pixels, scale = decode(make_jpeg(tmp_path / "a.jpg", 80, 40), 200)
    assert pixels.shape == (40, 80, 3)
    assert scale == 1.0


def test_applies_exif_rotation(tmp_path):
    # Orientation 6: stored landscape, displayed rotated 90° clockwise (portrait).
    pixels, scale = decode(make_jpeg(tmp_path / "a.jpg", 800, 400, orientation=6), 200)
    assert pixels.shape == (200, 100, 3)
    assert scale == pytest.approx(4.0)
    # The white left half ends up on top after a clockwise turn.
    assert pixels[:100].mean() > 200
    assert pixels[100:].mean() < 50


def test_decodes_bytes_and_drops_alpha(tmp_path):
    rgba = (pyvips.Image.black(60, 30, bands=4) + [10, 20, 30, 255]).cast("uchar").copy(interpretation="srgb")
    pixels, scale = decode(rgba.write_to_buffer(".png"), 200)
    assert pixels.shape == (30, 60, 3)
    assert tuple(pixels[0, 0]) == (10, 20, 30)
    assert scale == 1.0


def test_grayscale_becomes_rgb(tmp_path):
    path = tmp_path / "g.png"
    (pyvips.Image.black(40, 20) + 128).cast("uchar").write_to_file(str(path))
    pixels, _ = decode(path, 200)
    assert pixels.shape == (20, 40, 3)
