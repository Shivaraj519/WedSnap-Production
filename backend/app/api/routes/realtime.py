import asyncio
import logging

from fastapi import APIRouter, Depends, WebSocket
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.core.rate_limit import websocket_limiter
from app.core.slug import is_valid_slug
from app.db.session import get_db
from app.models.photo import Photo
from app.models.wedding import Wedding
from app.services.realtime import hub

logger = logging.getLogger(__name__)
router = APIRouter(tags=["realtime"])

PING_INTERVAL_SECONDS = 25.0  # keeps the connection alive through proxies


def _lookup(db: Session, slug: str):
    if not is_valid_slug(slug):
        return None
    wedding = db.scalar(select(Wedding).where(Wedding.slug == slug, Wedding.is_active.is_(True)))
    if wedding is None:
        return None
    latest = db.scalar(
        select(func.max(Photo.seq)).where(Photo.wedding_id == wedding.id, Photo.status == "ready")
    )
    return wedding.id, int(latest or 0)


@router.websocket("/ws/weddings/{slug}")
async def wedding_updates(websocket: WebSocket, slug: str, db: Session = Depends(get_db)) -> None:
    """Live updates for one wedding gallery.

    Messages from the server:
      {"type": "hello", "latest_seq": N}          sent once after connecting
      {"type": "photo.added", "seq": N, "photo_id": "..."}
      {"type": "photo.removed", "photo_id": "..."}
      {"type": "ping"}                            keep-alive, no reply needed
    The client then fetches new photos from /api/public/weddings/{slug}/photos?after=SEQ.
    """
    origin = websocket.headers.get("origin")
    if origin and origin.rstrip("/") not in get_settings().allowed_origins_list:
        await websocket.close(code=1008)
        return

    client_ip = websocket.client.host if websocket.client else "unknown"
    if not websocket_limiter.check(client_ip):
        await websocket.close(code=1013)
        return

    found = await run_in_threadpool(_lookup, db, slug)
    db.close()  # give the database connection back; this socket may stay open for hours
    if found is None:
        await websocket.close(code=1008)
        return
    wedding_id, latest_seq = found
    room = str(wedding_id)

    if hub.count(room) >= hub.max_per_wedding:
        await websocket.close(code=1013)  # too many viewers right now; the gallery falls back to polling
        return

    await websocket.accept()
    if not hub.add(room, websocket):
        await websocket.close(code=1013)
        return

    try:
        await websocket.send_json({"type": "hello", "latest_seq": latest_seq})
        while True:
            try:
                message = await asyncio.wait_for(websocket.receive(), timeout=PING_INTERVAL_SECONDS)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping"})
                continue
            if message["type"] == "websocket.disconnect":
                break
    except Exception:
        logger.debug("Realtime connection closed", exc_info=True)
    finally:
        hub.remove(room, websocket)