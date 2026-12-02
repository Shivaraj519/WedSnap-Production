import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.api.lookups import get_wedding_or_404
from app.core.rate_limit import get_client_ip
from app.core.security import generate_device_token, hash_token
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.models.camera_device import CameraDevice
from app.models.upload_job import UploadJob
from app.schemas.device import (
    DeviceAdminOut,
    DeviceCreate,
    DeviceCreated,
    DeviceList,
    UploadJobList,
    UploadJobOut,
)
from app.services.audit import record_audit
from app.services.devices import as_utc, device_stats, effective_status

router = APIRouter(prefix="/admin/weddings/{wedding_id}", tags=["admin: devices and uploads"])

MAX_ACTIVE_DEVICES_PER_WEDDING = 20


def to_device_out(device: CameraDevice, stats: dict | None = None) -> DeviceAdminOut:
    stats = stats or {}
    return DeviceAdminOut(
        id=device.id,
        wedding_id=device.wedding_id,
        name=device.name,
        device_type=device.device_type,
        status=effective_status(device),
        last_seen_at=as_utc(device.last_seen_at),
        last_error=device.last_error,
        reported_state=device.reported_state or {},
        created_at=device.created_at,
        revoked_at=as_utc(device.revoked_at),
        uploaded_count=stats.get("uploaded_count", 0),
        failed_jobs=stats.get("failed_jobs", 0),
        last_upload_at=stats.get("last_upload_at"),
    )


def to_job_out(job: UploadJob, device_name: str | None) -> UploadJobOut:
    return UploadJobOut(
        id=job.id,
        device_id=job.device_id,
        device_name=device_name,
        client_job_id=job.client_job_id,
        original_filename=job.original_filename,
        size_bytes=job.size_bytes,
        status=job.status,
        attempts=job.attempts,
        error_message=job.error_message,
        retry_requested=job.retry_requested,
        photo_id=job.photo_id,
        created_at=job.created_at,
        updated_at=job.updated_at,
        completed_at=as_utc(job.completed_at),
    )


def get_device_or_404(db: Session, wedding_id: uuid.UUID, device_id: uuid.UUID) -> CameraDevice:
    device = db.scalar(
        select(CameraDevice).where(CameraDevice.id == device_id, CameraDevice.wedding_id == wedding_id)
    )
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    return device


@router.post("/devices", response_model=DeviceCreated, status_code=201)
def create_device(
    wedding_id: uuid.UUID,
    payload: DeviceCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> DeviceCreated:
    """Register a camera bridge. The secret token is returned once and cannot be shown again."""
    wedding = get_wedding_or_404(db, wedding_id)
    active = db.scalar(
        select(func.count())
        .select_from(CameraDevice)
        .where(CameraDevice.wedding_id == wedding.id, CameraDevice.status != "revoked")
    ) or 0
    if active >= MAX_ACTIVE_DEVICES_PER_WEDDING:
        raise HTTPException(status_code=409, detail="This wedding already has the maximum number of devices")

    token = generate_device_token()
    device = CameraDevice(
        wedding_id=wedding.id,
        name=payload.name,
        device_type=payload.device_type,
        token_hash=hash_token(token),
    )
    db.add(device)
    db.flush()
    record_audit(
        db,
        actor_type="admin",
        actor_id=admin.id,
        action="device.created",
        entity_type="camera_device",
        entity_id=device.id,
        meta={"wedding_id": str(wedding.id), "device_type": payload.device_type},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(device)
    return DeviceCreated(**to_device_out(device).model_dump(), token=token)


@router.get("/devices", response_model=DeviceList)
def list_devices(
    wedding_id: uuid.UUID,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> DeviceList:
    wedding = get_wedding_or_404(db, wedding_id)
    devices = db.scalars(
        select(CameraDevice)
        .where(CameraDevice.wedding_id == wedding.id)
        .order_by(CameraDevice.created_at.desc(), CameraDevice.id)
    ).all()
    stats = device_stats(db, wedding.id)
    return DeviceList(items=[to_device_out(d, stats.get(d.id)) for d in devices])


@router.post("/devices/{device_id}/revoke", response_model=DeviceAdminOut)
def revoke_device(
    wedding_id: uuid.UUID,
    device_id: uuid.UUID,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> DeviceAdminOut:
    """Cut off a device immediately (for example a lost laptop). Its token stops working."""
    device = get_device_or_404(db, wedding_id, device_id)
    if device.status != "revoked":
        device.status = "revoked"
        device.revoked_at = datetime.now(timezone.utc)
        record_audit(
            db,
            actor_type="admin",
            actor_id=admin.id,
            action="device.revoked",
            entity_type="camera_device",
            entity_id=device.id,
            meta={"wedding_id": str(wedding_id)},
            ip_address=get_client_ip(request),
        )
        db.commit()
        db.refresh(device)
    return to_device_out(device, device_stats(db, wedding_id).get(device.id))


@router.get("/uploads", response_model=UploadJobList)
def list_upload_jobs(
    wedding_id: uuid.UUID,
    status_filter: Literal["received", "completed", "duplicate", "failed"] | None = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> UploadJobList:
    wedding = get_wedding_or_404(db, wedding_id)
    conditions = [UploadJob.wedding_id == wedding.id]
    if status_filter:
        conditions.append(UploadJob.status == status_filter)

    total = db.scalar(select(func.count()).select_from(UploadJob).where(*conditions)) or 0
    rows = db.execute(
        select(UploadJob, CameraDevice.name)
        .outerjoin(CameraDevice, UploadJob.device_id == CameraDevice.id)
        .where(*conditions)
        .order_by(UploadJob.created_at.desc(), UploadJob.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return UploadJobList(
        items=[to_job_out(job, device_name) for job, device_name in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/uploads/{job_id}/retry", response_model=UploadJobOut)
def request_upload_retry(
    wedding_id: uuid.UUID,
    job_id: uuid.UUID,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> UploadJobOut:
    """Ask the camera bridge to send a failed photo again.

    The server does not keep files that failed to upload, so the bridge (which still has the
    photo) picks this request up on its next status report and re-sends it.
    """
    row = db.execute(
        select(UploadJob, CameraDevice.name)
        .outerjoin(CameraDevice, UploadJob.device_id == CameraDevice.id)
        .where(UploadJob.id == job_id, UploadJob.wedding_id == wedding_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Upload not found")
    job, device_name = row
    if job.status != "failed":
        raise HTTPException(status_code=409, detail="Only failed uploads can be retried")
    if job.device_id is None:
        raise HTTPException(status_code=409, detail="The device that sent this upload no longer exists")

    if not job.retry_requested:
        job.retry_requested = True
        record_audit(
            db,
            actor_type="admin",
            actor_id=admin.id,
            action="upload.retry_requested",
            entity_type="upload_job",
            entity_id=job.id,
            meta={"wedding_id": str(wedding_id)},
            ip_address=get_client_ip(request),
        )
        db.commit()
        db.refresh(job)
    return to_job_out(job, device_name)