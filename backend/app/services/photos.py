import hashlib
import logging
import re
import uuid
from dataclasses import dataclass

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.photo import Photo
from app.models.wedding import Wedding
from app.services.images import process_image
from app.services.storage import StorageError

logger = logging.getLogger(__name__)

MAX_FILENAME_LENGTH = 150
READ_CHUNK_BYTES = 1024 * 1024


class FileTooLargeError(Exception):
    pass


def sanitize_filename(name: str | None, fallback: str = "photo.jpg") -> str:
    """Keep only a plain file name. Used for display and downloads, never for storage paths."""
    if not name:
        return fallback
    base = re.split(r"[\\/]", name)[-1]
    base = "".join(ch for ch in base if ch.isprintable()).strip().strip(".").strip()
    if not base:
        return fallback
    if len(base) > MAX_FILENAME_LENGTH:
        stem, dot, ext = base.rpartition(".")
        if dot and 0 < len(ext) <= 10:
            base = stem[: MAX_FILENAME_LENGTH - len(ext) - 1] + "." + ext
        else:
            base = base[:MAX_FILENAME_LENGTH]
    return base


def read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = upload.file.read(READ_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise FileTooLargeError()
        chunks.append(chunk)
    return b"".join(chunks)


def _folder(storage_path: str) -> str:
    return storage_path.rsplit("/", 1)[0]


def thumbnail_path(storage_path: str) -> str:
    return f"{_folder(storage_path)}/thumb.jpg"


def preview_path(storage_path: str) -> str:
    return f"{_folder(storage_path)}/preview.jpg"


def object_paths(storage_path: str) -> list[str]:
    """Every file stored for one photo: original, preview and thumbnail."""
    return [storage_path, preview_path(storage_path), thumbnail_path(storage_path)]


def collect_wedding_object_paths(db: Session, wedding: Wedding) -> list[str]:
    paths: list[str] = []
    for storage_path in db.scalars(select(Photo.storage_path).where(Photo.wedding_id == wedding.id)):
        paths.extend(object_paths(storage_path))
    if wedding.cover_image_path:
        paths.append(wedding.cover_image_path)
    return paths


@dataclass
class IngestResult:
    photo: Photo
    created: bool


def _find_existing(db: Session, wedding_id: uuid.UUID, sha256: str) -> Photo | None:
    return db.scalar(select(Photo).where(Photo.wedding_id == wedding_id, Photo.sha256 == sha256))


def _cleanup(storage, paths: list[str]) -> None:
    try:
        storage.delete(paths)
    except StorageError:
        logger.warning("Could not clean up %d stored files after a failed upload", len(paths))


def ingest_photo(
    db: Session,
    storage,
    wedding: Wedding,
    data: bytes,
    original_filename: str | None,
    device_id: uuid.UUID | None = None,
) -> IngestResult:
    """The one upload pipeline used by every source (admin, Android, DSLR).

    Order matters: nothing is registered in the database until every file is safely stored,
    so a photo can never appear in a gallery before it can be shown.
    Raises InvalidImageError (bad file) or StorageError (storage problem, safe to retry).
    """
    wedding_id = wedding.id
    sha256 = hashlib.sha256(data).hexdigest()

    existing = _find_existing(db, wedding_id, sha256)
    if existing is not None:
        return IngestResult(existing, False)

    processed = process_image(data)

    photo_id = uuid.uuid4()
    original_path = f"{wedding_id}/{photo_id}/original{processed.extension}"
    paths = object_paths(original_path)
    try:
        storage.upload(thumbnail_path(original_path), processed.thumbnail, "image/jpeg")
        storage.upload(preview_path(original_path), processed.preview, "image/jpeg")
        storage.upload(original_path, data, processed.content_type)  # byte-for-byte original
    except StorageError:
        _cleanup(storage, paths)
        raise

    photo = Photo(
        id=photo_id,
        wedding_id=wedding_id,
        device_id=device_id,
        sha256=sha256,
        storage_path=original_path,
        original_filename=sanitize_filename(original_filename, f"photo{processed.extension}"),
        content_type=processed.content_type,
        size_bytes=len(data),
        width=processed.width,
        height=processed.height,
        taken_at=processed.taken_at,
        exif=processed.exif,
    )
    db.add(photo)
    try:
        db.commit()
    except IntegrityError:
        # Another request stored the same photo a moment ago. Keep theirs, remove ours.
        db.rollback()
        _cleanup(storage, paths)
        existing = _find_existing(db, wedding_id, sha256)
        if existing is not None:
            return IngestResult(existing, False)
        raise
    except SQLAlchemyError:
        db.rollback()
        _cleanup(storage, paths)
        raise

    db.refresh(photo)
    return IngestResult(photo, True)