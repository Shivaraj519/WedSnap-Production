import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import (
    RateLimiter,
    download_limiter,
    gallery_limiter,
    get_client_ip,
    public_limiter,
)
from app.core.slug import is_valid_slug
from app.db.session import get_db
from app.models.photo import Photo
from app.models.wedding import Wedding
from app.schemas.gallery import PublicPhoto, PublicPhotoPage
from app.schemas.wedding import WeddingPublic
from app.services.photos import preview_path, thumbnail_path
from app.services.storage import StorageError, get_storage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/public", tags=["public"])


def enforce_rate_limit(limiter: RateLimiter, request: Request) -> None:
    if not limiter.check(get_client_ip(request)):
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a moment.",
            headers={"Retry-After": str(limiter.window_seconds)},
        )


def find_public_wedding(db: Session, slug: str) -> Wedding:
    """A missing, malformed or inactive wedding all look identical to the caller."""
    not_found = HTTPException(status_code=404, detail="Wedding not found")
    if not is_valid_slug(slug):
        raise not_found
    wedding = db.scalar(select(Wedding).where(Wedding.slug == slug, Wedding.is_active.is_(True)))
    if wedding is None:
        raise not_found
    return wedding


def cover_url_for(wedding: Wedding, storage) -> str | None:
    if not wedding.cover_image_path:
        return None
    try:
        urls = storage.sign([wedding.cover_image_path], get_settings().preview_url_expire_seconds)
    except StorageError:
        logger.warning("Could not sign the cover image for wedding %s", wedding.id)
        return None
    return urls.get(wedding.cover_image_path)


@router.get("/weddings/{slug}", response_model=WeddingPublic)
def get_public_wedding(
    slug: str,
    request: Request,
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> WeddingPublic:
    enforce_rate_limit(public_limiter, request)
    wedding = find_public_wedding(db, slug)
    return WeddingPublic(
        slug=wedding.slug,
        title=wedding.title,
        partner_one=wedding.partner_one,
        partner_two=wedding.partner_two,
        wedding_date=wedding.wedding_date,
        venue=wedding.venue,
        allow_downloads=wedding.allow_downloads,
        cover_image_url=cover_url_for(wedding, storage),
    )


@router.get("/weddings/{slug}/photos", response_model=PublicPhotoPage)
def list_public_photos(
    slug: str,
    request: Request,
    response: Response,
    limit: int = Query(30, ge=1, le=100),
    before: int | None = Query(None, ge=1, description="Older photos: only those with seq below this"),
    after: int | None = Query(None, ge=0, description="Newer photos: only those with seq above this"),
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> PublicPhotoPage:
    """Guest photo list.

    No cursor or `before`: newest first. `after`: oldest-first among the photos newer than
    that number, so a client can catch up in order and call again if `has_more` is true.
    """
    enforce_rate_limit(gallery_limiter, request)
    if before is not None and after is not None:
        raise HTTPException(status_code=400, detail="Use either 'before' or 'after', not both")
    wedding = find_public_wedding(db, slug)

    visible = (Photo.wedding_id == wedding.id, Photo.status == "ready")
    if after is not None:
        query = select(Photo).where(*visible, Photo.seq > after).order_by(Photo.seq.asc())
    else:
        query = select(Photo).where(*visible)
        if before is not None:
            query = query.where(Photo.seq < before)
        query = query.order_by(Photo.seq.desc())

    rows = list(db.scalars(query.limit(limit + 1)))
    has_more = len(rows) > limit
    rows = rows[:limit]
    total, latest_seq = db.execute(
        select(func.count(), func.coalesce(func.max(Photo.seq), 0)).where(*visible)
    ).one()

    try:
        urls = storage.sign(
            [path for p in rows for path in (thumbnail_path(p.storage_path), preview_path(p.storage_path))],
            get_settings().preview_url_expire_seconds,
        )
    except StorageError:
        logger.exception("Could not sign gallery images for wedding %s", wedding.id)
        raise HTTPException(status_code=502, detail="Photos are temporarily unavailable. Please try again.")

    response.headers["Cache-Control"] = "no-store"
    return PublicPhotoPage(
        items=[
            PublicPhoto(
                id=p.id,
                seq=p.seq,
                width=p.width,
                height=p.height,
                taken_at=p.taken_at,
                created_at=p.created_at,
                original_filename=p.original_filename,
                thumb_url=urls.get(thumbnail_path(p.storage_path)),
                preview_url=urls.get(preview_path(p.storage_path)),
            )
            for p in rows
        ],
        has_more=has_more,
        total=total,
        latest_seq=int(latest_seq),
    )


@router.get("/weddings/{slug}/photos/{photo_id}/download")
def download_original(
    slug: str,
    photo_id: uuid.UUID,
    request: Request,
    db: Session = Depends(get_db),
    storage=Depends(get_storage),
) -> RedirectResponse:
    """Redirects to a short-lived link for the original, full-quality file."""
    enforce_rate_limit(download_limiter, request)
    wedding = find_public_wedding(db, slug)
    if not wedding.allow_downloads:
        raise HTTPException(status_code=403, detail="Downloads are turned off for this gallery")

    photo = db.scalar(
        select(Photo).where(Photo.id == photo_id, Photo.wedding_id == wedding.id, Photo.status == "ready")
    )
    if photo is None:
        raise HTTPException(status_code=404, detail="Photo not found")

    try:
        urls = storage.sign(
            [photo.storage_path],
            get_settings().signed_url_expire_seconds,
            download_name=photo.original_filename,
        )
    except StorageError:
        logger.exception("Could not sign the download link for photo %s", photo_id)
        raise HTTPException(status_code=502, detail="Download is temporarily unavailable. Please try again.")
    url = urls.get(photo.storage_path)
    if url is None:
        raise HTTPException(status_code=502, detail="Download is temporarily unavailable. Please try again.")
    return RedirectResponse(url, status_code=302, headers={"Cache-Control": "no-store"})