import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.camera_device import CameraDevice
from app.models.photo import Photo
from app.models.upload_job import UploadJob

ONLINE_WINDOW = timedelta(seconds=90)  # seen within this long ago = online
TOUCH_INTERVAL = timedelta(seconds=15)  # write "last seen" at most this often


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def effective_status(device: CameraDevice, now: datetime | None = None) -> str:
    """pending (never connected), online, offline or revoked."""
    if device.status == "revoked":
        return "revoked"
    seen = as_utc(device.last_seen_at)
    if seen is None:
        return "pending"
    return "online" if (now or now_utc()) - seen <= ONLINE_WINDOW else "offline"


def touch_device(db: Session, device: CameraDevice) -> None:
    now = now_utc()
    seen = as_utc(device.last_seen_at)
    if seen is None or now - seen >= TOUCH_INTERVAL or device.status != "online":
        device.last_seen_at = now
        device.status = "online"
        db.commit()


def device_stats(db: Session, wedding_id: uuid.UUID) -> dict[uuid.UUID, dict]:
    """Per-device photo count, failed-upload count and last successful upload time."""
    stats: dict[uuid.UUID, dict] = {}

    def entry(device_id):
        return stats.setdefault(device_id, {"uploaded_count": 0, "failed_jobs": 0, "last_upload_at": None})

    for device_id, count in db.execute(
        select(Photo.device_id, func.count())
        .where(Photo.wedding_id == wedding_id, Photo.device_id.is_not(None))
        .group_by(Photo.device_id)
    ):
        entry(device_id)["uploaded_count"] = count
    for device_id, count in db.execute(
        select(UploadJob.device_id, func.count())
        .where(UploadJob.wedding_id == wedding_id, UploadJob.status == "failed", UploadJob.device_id.is_not(None))
        .group_by(UploadJob.device_id)
    ):
        entry(device_id)["failed_jobs"] = count
    for device_id, last in db.execute(
        select(UploadJob.device_id, func.max(UploadJob.completed_at))
        .where(UploadJob.wedding_id == wedding_id, UploadJob.status == "completed", UploadJob.device_id.is_not(None))
        .group_by(UploadJob.device_id)
    ):
        entry(device_id)["last_upload_at"] = as_utc(last)
    return stats