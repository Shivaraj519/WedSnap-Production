import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin
from app.api.lookups import get_wedding_or_404
from app.core.rate_limit import get_client_ip
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.models.wedding import Wedding
from app.schemas.wedding import WeddingAdminOut, WeddingCreate, WeddingList, WeddingUpdate
from app.services.audit import record_audit
from app.services.photos import collect_wedding_object_paths
from app.services.storage import StorageError, get_storage
from app.services.weddings import generate_unique_slug, slug_exists, to_admin_out

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/admin/weddings", tags=["admin: weddings"])


@router.get("", response_model=WeddingList)
def list_weddings(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    q: str | None = Query(None, max_length=100),
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> WeddingList:
    query = select(Wedding)
    count_query = select(func.count()).select_from(Wedding)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        condition = or_(
            Wedding.title.ilike(pattern),
            Wedding.partner_one.ilike(pattern),
            Wedding.partner_two.ilike(pattern),
            Wedding.slug.ilike(pattern),
        )
        query = query.where(condition)
        count_query = count_query.where(condition)

    total = db.scalar(count_query) or 0
    rows = db.scalars(
        query.order_by(Wedding.created_at.desc(), Wedding.id).limit(limit).offset(offset)
    ).all()
    return WeddingList(items=[to_admin_out(w) for w in rows], total=total, limit=limit, offset=offset)


@router.post("", response_model=WeddingAdminOut, status_code=201)
def create_wedding(
    payload: WeddingCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> WeddingAdminOut:
    if payload.slug:
        if slug_exists(db, payload.slug):
            raise HTTPException(status_code=409, detail="That gallery address is already taken")
        slug = payload.slug
    else:
        slug = generate_unique_slug(db, payload.title)

    wedding = Wedding(
        slug=slug,
        title=payload.title,
        partner_one=payload.partner_one,
        partner_two=payload.partner_two,
        wedding_date=payload.wedding_date,
        venue=payload.venue,
        is_active=payload.is_active,
        allow_downloads=payload.allow_downloads,
        retention_days=payload.retention_days,
        created_by=admin.id,
    )
    db.add(wedding)
    try:
        db.flush()
        record_audit(
            db,
            actor_type="admin",
            actor_id=admin.id,
            action="wedding.created",
            entity_type="wedding",
            entity_id=wedding.id,
            meta={"slug": slug},
            ip_address=get_client_ip(request),
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="That gallery address is already taken")

    db.refresh(wedding)
    return to_admin_out(wedding)


@router.get("/{wedding_id}", response_model=WeddingAdminOut)
def get_wedding(
    wedding_id: uuid.UUID,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> WeddingAdminOut:
    return to_admin_out(get_wedding_or_404(db, wedding_id))


@router.patch("/{wedding_id}", response_model=WeddingAdminOut)
def update_wedding(
    wedding_id: uuid.UUID,
    payload: WeddingUpdate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
) -> WeddingAdminOut:
    wedding = get_wedding_or_404(db, wedding_id)
    changes = payload.model_dump(exclude_unset=True)
    if changes:
        for field, value in changes.items():
            setattr(wedding, field, value)
        record_audit(
            db,
            actor_type="admin",
            actor_id=admin.id,
            action="wedding.updated",
            entity_type="wedding",
            entity_id=wedding.id,
            meta={"fields": sorted(changes)},
            ip_address=get_client_ip(request),
        )
        db.commit()
        db.refresh(wedding)
    return to_admin_out(wedding)


@router.delete("/{wedding_id}", status_code=204)
def delete_wedding(
    wedding_id: uuid.UUID,
    request: Request,
    admin: AdminUser = Depends(get_current_admin),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> Response:
    wedding = get_wedding_or_404(db, wedding_id)

    # Remove the stored files first. If that fails, nothing is deleted and the admin can retry.
    try:
        storage.delete(collect_wedding_object_paths(db, wedding))
    except StorageError:
        logger.exception("Could not delete stored files for wedding %s", wedding_id)
        raise HTTPException(
            status_code=502,
            detail="Could not remove the stored photos, so the wedding was not deleted. Please try again.",
        )

    record_audit(
        db,
        actor_type="admin",
        actor_id=admin.id,
        action="wedding.deleted",
        entity_type="wedding",
        entity_id=wedding.id,
        meta={"slug": wedding.slug},
        ip_address=get_client_ip(request),
    )
    db.delete(wedding)
    db.commit()
    return Response(status_code=204)