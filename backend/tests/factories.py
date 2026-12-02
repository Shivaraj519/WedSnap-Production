import io
import os

from PIL import Image


def make_exif(make=None, model=None, taken=None, orientation=None, gps=False):
    exif = Image.Exif()
    if make:
        exif[0x010F] = make
    if model:
        exif[0x0110] = model
    if orientation:
        exif[0x0112] = orientation
    if taken:
        exif.get_ifd(0x8769)[0x9003] = taken
    if gps:
        exif.get_ifd(0x8825)[1] = "N"
    return exif


def make_image(fmt="JPEG", size=(800, 600), color=(200, 120, 60), mode="RGB", exif=None) -> bytes:
    """A small, valid test image. Different colours give different bytes."""
    image = Image.new(mode, size, color)
    buffer = io.BytesIO()
    options = {}
    if exif is not None:
        options["exif"] = exif.tobytes()
    image.save(buffer, fmt, **options)
    return buffer.getvalue()


def make_noisy_jpeg(size=(400, 300)) -> bytes:
    """A noisy image that is big enough to be cut in half for truncation tests."""
    image = Image.frombytes("RGB", size, os.urandom(size[0] * size[1] * 3))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=95)
    return buffer.getvalue()