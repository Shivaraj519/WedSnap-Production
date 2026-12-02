import logging
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.api.lookups import get_wedding_or_404
from app.core.config import get_settings
from app.core.rate_limit import get_client_ip
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.gallery import CoverOut
from app.services.audit import record_audit
from app.services.images import COVER_EDGE, InvalidImageError, process_image
from app.services.photos import FileTooLargeError, read_upload_limited
from app.services.storage import StorageError, get_storage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/weddings/{wedding_id}/cover", tags=["admin: cover image"])


def _best_effort_delete(storage, path: str) -> None:
    try:
        storage.delete([path])
    except StorageError:
        logger.warning("Could not remove an old cover image file")


@router.post("", response_model=CoverOut)
def upload_cover(
    wedding_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> CoverOut:
    """Set or replace the wedding's cover image (stored privately, shown through temporary links)."""
    settings = get_settings()
    wedding = get_wedding_or_404(db, wedding_id)
    wedding_key = wedding.id
    old_path = wedding.cover_image_path

    try:
        data = read_upload_limited(file, settings.max_upload_bytes)
    except FileTooLargeError:
        raise HTTPException(status_code=413, detail=f"File is larger than the {settings.max_upload_mb} MB limit")
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty")

    try:
        processed = process_image(data, preview_edge=COVER_EDGE)
    except InvalidImageError as exc:
        raise HTTPException(status_code=415, detail=str(exc))

    new_path = f"{wedding_key}/cover/{uuid.uuid4()}.jpg"
    try:
        storage.upload(new_path, processed.preview, "image/jpeg")
    except StorageError:
        logger.exception("Cover upload failed for wedding %s", wedding_key)
        raise HTTPException(status_code=502, detail="Photo storage is temporarily unavailable. Please try again.")

    wedding.cover_image_path = new_path
    record_audit(
        db,
        actor_type="admin",
        actor_id=admin.id,
        action="wedding.cover_updated",
        entity_type="wedding",
        entity_id=wedding_key,
        ip_address=get_client_ip(request),
    )
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        _best_effort_delete(storage, new_path)
        raise

    if old_path:
        _best_effort_delete(storage, old_path)

    try:
        cover_url = storage.sign([new_path], settings.preview_url_expire_seconds).get(new_path)
    except StorageError:
        cover_url = None
    return CoverOut(has_cover=True, cover_image_url=cover_url)


@router.delete("", status_code=204)
def delete_cover(
    wedding_id: uuid.UUID,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> Response:
    wedding = get_wedding_or_404(db, wedding_id)
    if wedding.cover_image_path:
        try:
            storage.delete([wedding.cover_image_path])
        except StorageError:
            logger.exception("Could not delete the cover image of wedding %s", wedding_id)
            raise HTTPException(status_code=502, detail="Could not remove the cover image. Please try again.")
        wedding.cover_image_path = None
        record_audit(
            db,
            actor_type="admin",
            actor_id=admin.id,
            action="wedding.cover_removed",
            entity_type="wedding",
            entity_id=wedding.id,
            ip_address=get_client_ip(request),
        )
        db.commit()
    return Response(status_code=204)