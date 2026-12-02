import logging
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.api.lookups import get_wedding_or_404
from app.core.config import get_settings
from app.core.rate_limit import get_client_ip
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.models.photo import Photo
from app.schemas.gallery import PhotoStatusUpdate
from app.schemas.photo import PhotoAdminList, PhotoAdminOut, PhotoUploadOut
from app.services.audit import record_audit
from app.services.images import InvalidImageError
from app.services.photos import (
    FileTooLargeError,
    ingest_photo,
    object_paths,
    read_upload_limited,
    thumbnail_path,
)
from app.services.realtime import photo_added_message, photo_removed_message, publish
from app.services.storage import StorageError, get_storage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/weddings/{wedding_id}/photos", tags=["admin: photos"])


def _with_thumbnail(photo: Photo, storage) -> PhotoAdminOut:
    item = PhotoAdminOut.model_validate(photo)
    try:
        urls = storage.sign([thumbnail_path(photo.storage_path)], get_settings().preview_url_expire_seconds)
        item.thumb_url = urls.get(thumbnail_path(photo.storage_path))
    except StorageError:
        logger.warning("Could not sign a thumbnail for photo %s", photo.id)
    return item


@router.post("", response_model=PhotoUploadOut, status_code=201)
def upload_photo(
    wedding_id: uuid.UUID,
    response: Response,
    file: UploadFile = File(...),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> PhotoUploadOut:
    """Upload one photo. Sending the same photo again is safe: it returns the existing one (200)."""
    settings = get_settings()
    wedding = get_wedding_or_404(db, wedding_id)

    try:
        data = read_upload_limited(file, settings.max_upload_bytes)
    except FileTooLargeError:
        raise HTTPException(status_code=413, detail=f"File is larger than the {settings.max_upload_mb} MB limit")
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")

    try:
        result = ingest_photo(db, storage, wedding, data, file.filename)
    except InvalidImageError as exc:
        raise HTTPException(status_code=415, detail=str(exc))
    except StorageError:
        logger.exception("Photo storage failed for wedding %s", wedding_id)
        raise HTTPException(status_code=502, detail="Photo storage is temporarily unavailable. Please try again.")

    photo = result.photo
    if result.created:
        publish(wedding_id, photo_added_message(photo))
    else:
        response.status_code = 200
    return PhotoUploadOut(
        id=photo.id,
        seq=photo.seq,
        duplicate=not result.created,
        sha256=photo.sha256,
        original_filename=photo.original_filename,
        content_type=photo.content_type,
        size_bytes=photo.size_bytes,
        width=photo.width,
        height=photo.height,
        created_at=photo.created_at,
    )


@router.get("", response_model=PhotoAdminList)
def list_photos(
    wedding_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> PhotoAdminList:
    wedding = get_wedding_or_404(db, wedding_id)
    total = db.scalar(select(func.count()).select_from(Photo).where(Photo.wedding_id == wedding.id)) or 0
    rows = db.scalars(
        select(Photo).where(Photo.wedding_id == wedding.id).order_by(Photo.seq.desc()).limit(limit).offset(offset)
    ).all()

    urls: dict[str, str] = {}
    try:
        urls = storage.sign([thumbnail_path(p.storage_path) for p in rows], get_settings().preview_url_expire_seconds)
    except StorageError:
        logger.warning("Could not sign thumbnails for wedding %s", wedding_id)

    items = []
    for photo in rows:
        item = PhotoAdminOut.model_validate(photo)
        item.thumb_url = urls.get(thumbnail_path(photo.storage_path))
        items.append(item)
    return PhotoAdminList(items=items, total=total, limit=limit, offset=offset)


@router.patch("/{photo_id}", response_model=PhotoAdminOut)
def update_photo_status(
    wedding_id: uuid.UUID,
    photo_id: uuid.UUID,
    payload: PhotoStatusUpdate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> PhotoAdminOut:
    """Hide a photo from guests (status "hidden") or show it again (status "ready")."""
    photo = db.scalar(select(Photo).where(Photo.id == photo_id, Photo.wedding_id == wedding_id))
    if photo is None:
        raise HTTPException(status_code=404, detail="Photo not found")

    if photo.status != payload.status:
        photo.status = payload.status
        record_audit(
            db,
            actor_type="admin",
            actor_id=admin.id,
            action="photo.hidden" if payload.status == "hidden" else "photo.unhidden",
            entity_type="photo",
            entity_id=photo.id,
            meta={"wedding_id": str(wedding_id)},
            ip_address=get_client_ip(request),
        )
        db.commit()
        db.refresh(photo)
        if payload.status == "hidden":
            publish(wedding_id, photo_removed_message(photo.id))
        else:
            publish(wedding_id, photo_added_message(photo))
    return _with_thumbnail(photo, storage)


@router.delete("/{photo_id}", status_code=204)
def delete_photo(
    wedding_id: uuid.UUID,
    photo_id: uuid.UUID,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> Response:
    photo = db.scalar(select(Photo).where(Photo.id == photo_id, Photo.wedding_id == wedding_id))
    if photo is None:
        raise HTTPException(status_code=404, detail="Photo not found")

    try:
        storage.delete(object_paths(photo.storage_path))
    except StorageError:
        logger.exception("Could not delete stored files for photo %s", photo_id)
        raise HTTPException(status_code=502, detail="Could not remove the stored files. Please try again.")

    record_audit(
        db,
        actor_type="admin",
        actor_id=admin.id,
        action="photo.deleted",
        entity_type="photo",
        entity_id=photo.id,
        meta={"wedding_id": str(wedding_id)},
        ip_address=get_client_ip(request),
    )
    removed_id = photo.id
    db.delete(photo)
    db.commit()
    publish(wedding_id, photo_removed_message(removed_id))
    return Response(status_code=204)