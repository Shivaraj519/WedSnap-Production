import io
from dataclasses import dataclass
from datetime import datetime, timezone

from PIL import Image, ImageOps, UnidentifiedImageError

PREVIEW_EDGE = 1600
COVER_EDGE = 2400
THUMBNAIL_EDGE = 480
PREVIEW_QUALITY = 85
THUMBNAIL_QUALITY = 80

# Largest image (in pixels) accepted per format. Protects the server's memory.
MAX_PIXELS = {"jpeg": 100_000_000, "png": 40_000_000, "webp": 40_000_000}

_PIL_FORMATS = {"jpeg": "JPEG", "png": "PNG", "webp": "WEBP"}
_CONTENT_TYPES = {"jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
_EXTENSIONS = {"jpeg": ".jpg", "png": ".png", "webp": ".webp"}
_HEIC_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis", b"mif1", b"msf1"}

# Only these EXIF fields are ever stored. GPS location is deliberately not on the list.
_EXIF_BASE_TAGS = {0x010F: "make", 0x0110: "model", 0x0112: "orientation"}
_EXIF_SUB_TAGS = {
    0x829A: "exposure_time",
    0x829D: "f_number",
    0x8827: "iso",
    0x920A: "focal_length",
    0x9003: "date_time_original",
    0xA434: "lens_model",
}
_EXIF_IFD_POINTER = 0x8769
EXIF_FIELD_NAMES = set(_EXIF_BASE_TAGS.values()) | set(_EXIF_SUB_TAGS.values())


class InvalidImageError(Exception):
    """The upload is not an acceptable image. The message is safe to show to users."""


@dataclass
class ProcessedImage:
    content_type: str
    extension: str
    width: int
    height: int
    exif: dict
    taken_at: datetime | None
    preview: bytes
    thumbnail: bytes


def detect_image_type(data: bytes) -> str | None:
    """Identify a file by its first bytes. File names and headers are never trusted."""
    if data[:3] == b"\xff\xd8\xff":
        return "jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    if data[4:8] == b"ftyp" and data[8:12] in _HEIC_BRANDS:
        return "heic"
    return None


def _clean_exif_value(value):
    if isinstance(value, bytes):
        value = value.decode("utf-8", "ignore")
    if isinstance(value, str):
        text = value.replace("\x00", "").strip()
        return text[:200] or None
    if isinstance(value, (bool, int)):
        return value
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return round(number, 6)


def extract_exif(image) -> dict:
    """Return a small, JSON-safe subset of the EXIF data. Never raises."""
    try:
        exif = image.getexif()
        found = {name: exif[tag] for tag, name in _EXIF_BASE_TAGS.items() if tag in exif}
        sub_ifd = exif.get_ifd(_EXIF_IFD_POINTER)
        found.update({name: sub_ifd[tag] for tag, name in _EXIF_SUB_TAGS.items() if tag in sub_ifd})
    except Exception:
        return {}
    cleaned = {}
    for name, value in found.items():
        value = _clean_exif_value(value)
        if value is not None:
            cleaned[name] = value
    return cleaned


def parse_exif_datetime(value) -> datetime | None:
    """EXIF dates have no time zone: this is the camera's clock time, labelled UTC."""
    if not isinstance(value, str):
        return None
    try:
        return datetime.strptime(value, "%Y:%m:%d %H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _to_rgb(image):
    if image.mode == "RGB":
        return image
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _encode_jpeg(image, max_edge: int, quality: int, icc_profile) -> bytes:
    resized = image.copy()
    resized.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)  # never enlarges
    buffer = io.BytesIO()
    options = {"quality": quality, "optimize": True, "progressive": True}
    if icc_profile:
        options["icc_profile"] = icc_profile
    resized.save(buffer, "JPEG", **options)
    return buffer.getvalue()


def process_image(data: bytes, preview_edge: int = PREVIEW_EDGE) -> ProcessedImage:
    """Validate an upload and build its preview and thumbnail.

    The original bytes are never modified; the caller stores them as they are.
    Decoding the whole file also catches truncated (interrupted) uploads.
    """
    kind = detect_image_type(data)
    if kind == "heic":
        raise InvalidImageError(
            "HEIC photos are not supported yet. Set the phone or camera to save JPEG and upload again."
        )
    if kind is None:
        raise InvalidImageError("Unsupported file type. Please upload a JPEG, PNG or WebP image.")

    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format != _PIL_FORMATS[kind]:
                raise InvalidImageError("The file contents do not match its image type.")
            raw_width, raw_height = image.size
            if raw_width * raw_height > MAX_PIXELS[kind]:
                raise InvalidImageError("The image dimensions are too large.")

            exif_data = extract_exif(image)
            orientation = exif_data.get("orientation")
            icc_profile = image.info.get("icc_profile")

            if kind == "jpeg":
                # Lets the decoder shrink huge JPEGs while reading, which saves memory.
                image.draft("RGB", (preview_edge, preview_edge))
            image.load()

            oriented = ImageOps.exif_transpose(image)
            rgb = _to_rgb(oriented)
            icc = icc_profile if oriented.mode == "RGB" else None

            if orientation in (5, 6, 7, 8):
                width, height = raw_height, raw_width
            else:
                width, height = raw_width, raw_height

            preview = _encode_jpeg(rgb, preview_edge, PREVIEW_QUALITY, icc)
            thumbnail = _encode_jpeg(rgb, THUMBNAIL_EDGE, THUMBNAIL_QUALITY, icc)
    except InvalidImageError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise InvalidImageError("The file is not a valid, complete image.") from exc

    return ProcessedImage(
        content_type=_CONTENT_TYPES[kind],
        extension=_EXTENSIONS[kind],
        width=width,
        height=height,
        exif=exif_data,
        taken_at=parse_exif_datetime(exif_data.get("date_time_original")),
        preview=preview,
        thumbnail=thumbnail,
    )