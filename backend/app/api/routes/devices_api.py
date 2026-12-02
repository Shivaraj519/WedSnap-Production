import logging
import uuid

from fastapi import APIRouter, Depends, File, Header, HTTPException, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_device
from app.core.config import get_settings
from app.core.rate_limit import device_upload_limiter
from app.db.session import get_db
from app.models.camera_device import CameraDevice
from app.models.photo import Photo
from app.models.upload_job import UploadJob
from app.models.wedding import Wedding
from app.schemas.device import (
    DeviceHeartbeat,
    DeviceInfo,
    DeviceUploadOut,
    HeartbeatResponse,
)
from app.services.devices import now_utc
from app.services.images import InvalidImageError
from app.services.photos import (
    FileTooLargeError,
    IngestResult,
    ingest_photo,
    read_upload_limited,
    sanitize_filename,
)
from app.services.realtime import photo_added_message, publish
from app.services.storage import StorageError, get_storage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/device", tags=["camera bridge"])

MAX_RETRY_IDS_PER_HEARTBEAT = 50


def _get_wedding(db: Session, device: CameraDevice) -> Wedding:
    wedding = db.get(Wedding, device.wedding_id)
    if wedding is None:
        raise HTTPException(status_code=404, detail="Wedding not found")
    return wedding


def _upload_out(job: UploadJob, photo: Photo) -> DeviceUploadOut:
    duplicate = job.status == "duplicate"
    return DeviceUploadOut(
        job_id=job.id,
        photo_id=photo.id,
        seq=photo.seq,
        status="duplicate" if duplicate else "completed",
        duplicate=duplicate,
        sha256=photo.sha256,
        width=photo.width,
        height=photo.height,
    )


def _find_job(db: Session, device_id: uuid.UUID, client_job_id: str) -> UploadJob | None:
    return db.scalar(
        select(UploadJob).where(UploadJob.device_id == device_id, UploadJob.client_job_id == client_job_id)
    )


def _begin_job(
    db: Session,
    device: CameraDevice,
    wedding_id: uuid.UUID,
    client_job_id: str,
    filename: str,
    size_bytes: int | None,
) -> UploadJob:
    """Create the job record, or count another attempt on an existing one."""
    job = _find_job(db, device.id, client_job_id)
    if job is None:
        job = UploadJob(
            wedding_id=wedding_id,
            device_id=device.id,
            client_job_id=client_job_id,
            original_filename=filename,
            size_bytes=size_bytes,
            status="received",
            attempts=1,
        )
        db.add(job)
        try:
            db.commit()
            return job
        except IntegrityError:  # the same job arrived twice at the same moment
            db.rollback()
            job = _find_job(db, device.id, client_job_id)
            if job is None:
                raise
    job.attempts += 1
    job.status = "received"
    job.error_message = None
    job.size_bytes = size_bytes
    job.original_filename = filename
    job.retry_requested = False
    db.commit()
    return job


def _fail_job(db: Session, job: UploadJob, message: str) -> None:
    db.rollback()
    job.status = "failed"
    job.error_message = message[:300]
    db.commit()


def _complete_job(db: Session, job: UploadJob, result: IngestResult) -> None:
    job.photo_id = result.photo.id
    job.sha256 = result.photo.sha256
    job.status = "completed" if result.created else "duplicate"
    job.error_message = None
    job.retry_requested = False
    job.completed_at = now_utc()
    db.commit()


@router.get("/me", response_model=DeviceInfo)
def device_info(device: CameraDevice = Depends(get_current_device), db: Session = Depends(get_db)) -> DeviceInfo:
    """Lets the bridge check its token and see which wedding it belongs to."""
    wedding = _get_wedding(db, device)
    return DeviceInfo(
        device_id=device.id,
        name=device.name,
        device_type=device.device_type,
        wedding_id=wedding.id,
        wedding_slug=wedding.slug,
        wedding_title=wedding.title,
    )


@router.post("/heartbeat", response_model=HeartbeatResponse)
def heartbeat(
    payload: DeviceHeartbeat,
    device: CameraDevice = Depends(get_current_device),
    db: Session = Depends(get_db),
) -> HeartbeatResponse:
    """Status report from the bridge. The reply lists photos the admin asked to be re-sent."""
    now = now_utc()
    state = payload.model_dump(exclude={"last_error"}, exclude_none=True)
    state["reported_at"] = now.isoformat()
    device.reported_state = state
    device.last_error = payload.last_error
    device.last_seen_at = now
    device.status = "online"

    wedding = db.get(Wedding, device.wedding_id)
    retry_ids = list(
        db.scalars(
            select(UploadJob.client_job_id)
            .where(
                UploadJob.device_id == device.id,
                UploadJob.status == "failed",
                UploadJob.retry_requested.is_(True),
            )
            .order_by(UploadJob.updated_at)
            .limit(MAX_RETRY_IDS_PER_HEARTBEAT)
        )
    )
    db.commit()
    return HeartbeatResponse(
        server_time=now,
        wedding_active=bool(wedding and wedding.is_active),
        retry_client_job_ids=retry_ids,
    )


@router.post("/photos", response_model=DeviceUploadOut, status_code=201)
def upload_photo(
    response: Response,
    file: UploadFile = File(...),
    x_client_job_id: str = Header(..., pattern=r"^[A-Za-z0-9._:\-]{1,100}$"),
    device: CameraDevice = Depends(get_current_device),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> DeviceUploadOut:
    """Upload one photo from a camera bridge.

    Safe to repeat: the X-Client-Job-Id header identifies the photo, so a retry after a
    network failure never creates a second copy.
    Answers: 201 new photo, 200 already stored. 400/413/415 mean the file itself is bad
    (do not retry). 429, 502 and network errors mean "try again later".
    """
    if not device_upload_limiter.check(str(device.id)):
        raise HTTPException(
            status_code=429,
            detail="Too many uploads too quickly. Please slow down.",
            headers={"Retry-After": str(device_upload_limiter.window_seconds)},
        )

    settings = get_settings()
    wedding = _get_wedding(db, device)
    wedding_id = wedding.id

    # A job that already finished is answered from the record, without touching the file.
    finished = _find_job(db, device.id, x_client_job_id)
    if finished is not None and finished.status in ("completed", "duplicate") and finished.photo_id:
        photo = db.get(Photo, finished.photo_id)
        if photo is not None:
            response.status_code = 200
            return _upload_out(finished, photo)

    filename = sanitize_filename(file.filename)
    try:
        data = read_upload_limited(file, settings.max_upload_bytes)
    except FileTooLargeError:
        job = _begin_job(db, device, wedding_id, x_client_job_id, filename, None)
        _fail_job(db, job, f"File is larger than the {settings.max_upload_mb} MB limit")
        raise HTTPException(status_code=413, detail=f"File is larger than the {settings.max_upload_mb} MB limit")
    if not data:
        job = _begin_job(db, device, wedding_id, x_client_job_id, filename, 0)
        _fail_job(db, job, "The uploaded file is empty")
        raise HTTPException(status_code=400, detail="The uploaded file is empty")

    job = _begin_job(db, device, wedding_id, x_client_job_id, filename, len(data))
    try:
        result = ingest_photo(db, storage, wedding, data, filename, device_id=device.id)
    except InvalidImageError as exc:
        _fail_job(db, job, str(exc))
        raise HTTPException(status_code=415, detail=str(exc))
    except StorageError:
        logger.exception("Storage failed for device upload %s", x_client_job_id)
        _fail_job(db, job, "Photo storage was temporarily unavailable")
        raise HTTPException(status_code=502, detail="Photo storage is temporarily unavailable. Please try again.")
    except Exception:
        logger.exception("Unexpected error during device upload %s", x_client_job_id)
        _fail_job(db, job, "Unexpected server error")
        raise

    _complete_job(db, job, result)
    if result.created:
        publish(wedding_id, photo_added_message(result.photo))
    else:
        response.status_code = 200
    return _upload_out(job, result.photo)