import asyncio
import logging
from collections import defaultdict

import anyio.from_thread

logger = logging.getLogger(__name__)

SEND_TIMEOUT_SECONDS = 3.0
MAX_CONNECTIONS_PER_WEDDING = 1000


class RealtimeHub:
    """Keeps track of open guest connections per wedding and sends them small events.

    Lives in this server process. With more than one backend instance, guests on another
    instance would not get the push; the gallery's polling fallback covers that case.
    """

    def __init__(self, max_per_wedding: int = MAX_CONNECTIONS_PER_WEDDING) -> None:
        self.max_per_wedding = max_per_wedding
        self._rooms: dict[str, set] = defaultdict(set)

    def count(self, wedding_id: str) -> int:
        return len(self._rooms.get(wedding_id, ()))

    def add(self, wedding_id: str, websocket) -> bool:
        room = self._rooms[wedding_id]
        if len(room) >= self.max_per_wedding:
            return False
        room.add(websocket)
        return True

    def remove(self, wedding_id: str, websocket) -> None:
        room = self._rooms.get(wedding_id)
        if room is None:
            return
        room.discard(websocket)
        if not room:
            self._rooms.pop(wedding_id, None)

    def reset(self) -> None:
        self._rooms.clear()

    async def broadcast(self, wedding_id: str, message: dict) -> int:
        """Send to everyone watching this wedding. Dead or slow connections are dropped."""
        room = list(self._rooms.get(wedding_id, ()))
        if not room:
            return 0

        async def send(websocket) -> bool:
            try:
                await asyncio.wait_for(websocket.send_json(message), SEND_TIMEOUT_SECONDS)
                return True
            except Exception:
                return False

        results = await asyncio.gather(*(send(ws) for ws in room))
        for websocket, ok in zip(room, results):
            if not ok:
                self.remove(wedding_id, websocket)
        return sum(results)


hub = RealtimeHub()


def publish(wedding_id, message: dict) -> None:
    """Call from normal (synchronous) route functions. Never raises."""
    key = str(wedding_id)
    if hub.count(key) == 0:
        return
    try:
        anyio.from_thread.run(hub.broadcast, key, message)
    except RuntimeError:
        logger.debug("Realtime publish skipped: not running inside the web server")
    except Exception:
        logger.exception("Realtime broadcast failed")


def photo_added_message(photo) -> dict:
    # Only ids and a counter go over the socket. Guests then fetch the photo, with its
    # temporary image links, through the normal gallery endpoint.
    return {"type": "photo.added", "seq": photo.seq, "photo_id": str(photo.id)}


def photo_removed_message(photo_id) -> dict:
    return {"type": "photo.removed", "photo_id": str(photo_id)}