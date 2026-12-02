import io
from datetime import datetime, timezone

import pytest
from PIL import Image

from app.services import images
from app.services.images import InvalidImageError, detect_image_type, process_image
from tests.factories import make_exif, make_image, make_noisy_jpeg

HEIC_SAMPLE = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 32


@pytest.mark.parametrize("fmt,expected", [("JPEG", "jpeg"), ("PNG", "png"), ("WEBP", "webp")])
def test_detect_image_type(fmt, expected):
    assert detect_image_type(make_image(fmt=fmt)) == expected


def test_detect_returns_none_for_unknown_data():
    assert detect_image_type(b"MZ\x90\x00 not an image") is None
    assert detect_image_type(b"") is None


def test_detect_recognises_heic():
    assert detect_image_type(HEIC_SAMPLE) == "heic"


def test_process_jpeg_creates_preview_and_thumbnail():
    result = process_image(make_image(size=(4000, 3000)))
    assert result.content_type == "image/jpeg"
    assert result.extension == ".jpg"
    assert (result.width, result.height) == (4000, 3000)
    preview = Image.open(io.BytesIO(result.preview))
    thumbnail = Image.open(io.BytesIO(result.thumbnail))
    assert preview.format == "JPEG" and preview.size == (1600, 1200)
    assert thumbnail.format == "JPEG" and thumbnail.size == (480, 360)


def test_small_images_are_never_upscaled():
    result = process_image(make_image(size=(200, 100)))
    assert Image.open(io.BytesIO(result.preview)).size == (200, 100)
    assert Image.open(io.BytesIO(result.thumbnail)).size == (200, 100)


def test_exif_orientation_is_applied_to_dimensions():
    data = make_image(size=(800, 600), exif=make_exif(orientation=6))
    result = process_image(data)
    assert (result.width, result.height) == (600, 800)
    assert Image.open(io.BytesIO(result.preview)).size == (600, 800)


def test_exif_fields_are_extracted_and_gps_is_excluded():
    exif = make_exif(make="TestMake", model="TestCam", taken="2026:12:06 10:30:00", gps=True)
    data = make_image(exif=exif)
    written = Image.open(io.BytesIO(data)).getexif().get_ifd(0x8769)
    if 0x9003 not in written:
        pytest.skip("this Pillow version cannot write the EXIF test data")
    result = process_image(data)
    assert result.exif["make"] == "TestMake"
    assert result.exif["model"] == "TestCam"
    assert result.exif["date_time_original"] == "2026:12:06 10:30:00"
    assert set(result.exif) <= images.EXIF_FIELD_NAMES
    assert result.taken_at == datetime(2026, 12, 6, 10, 30, 0, tzinfo=timezone.utc)


def test_png_with_transparency_is_processed():
    result = process_image(make_image(fmt="PNG", mode="RGBA", color=(255, 0, 0, 128)))
    assert result.content_type == "image/png"
    assert result.extension == ".png"
    preview = Image.open(io.BytesIO(result.preview))
    assert preview.format == "JPEG" and preview.mode == "RGB"


def test_webp_is_processed():
    result = process_image(make_image(fmt="WEBP"))
    assert result.content_type == "image/webp"
    assert result.extension == ".webp"


def test_truncated_jpeg_is_rejected():
    data = make_noisy_jpeg()
    with pytest.raises(InvalidImageError):
        process_image(data[: len(data) // 2])


def test_garbage_with_png_header_is_rejected():
    with pytest.raises(InvalidImageError):
        process_image(b"\x89PNG\r\n\x1a\n" + b"this is not really a png")


def test_heic_is_rejected_with_clear_message():
    with pytest.raises(InvalidImageError) as error:
        process_image(HEIC_SAMPLE)
    assert "HEIC" in str(error.value)


def test_oversized_dimensions_are_rejected(monkeypatch):
    monkeypatch.setitem(images.MAX_PIXELS, "jpeg", 100)
    with pytest.raises(InvalidImageError) as error:
        process_image(make_image(size=(20, 20)))
    assert "dimensions" in str(error.value)