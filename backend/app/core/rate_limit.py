import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import Request

ALL_LIMITERS: list["RateLimiter"] = []


class RateLimiter:
    """Sliding-window limiter kept in memory (fine for one backend instance)."""

    def __init__(self, max_calls: int, window_seconds: int, clock: Callable[[], float] = time.monotonic) -> None:
        self.max_calls = max_calls
        self.window_seconds = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        ALL_LIMITERS.append(self)

    def check(self, key: str) -> bool:
        """Record an attempt. Returns False if the key is over its limit."""
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= self.window_seconds:
                hits.popleft()
            if len(hits) >= self.max_calls:
                return False
            hits.append(now)
            return True

    def clear(self) -> None:
        with self._lock:
            self._hits.clear()


def clear_all_limiters() -> None:
    for limiter in ALL_LIMITERS:
        limiter.clear()


def get_client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


# 10 login attempts per minute per IP address
login_limiter = RateLimiter(max_calls=10, window_seconds=60)

# Wedding venues share one Wi-Fi address, so the guest limits below are generous.
public_limiter = RateLimiter(max_calls=300, window_seconds=60)  # wedding details
gallery_limiter = RateLimiter(max_calls=1200, window_seconds=60)  # photo lists and polling
download_limiter = RateLimiter(max_calls=600, window_seconds=60)  # download links
websocket_limiter = RateLimiter(max_calls=600, window_seconds=60)  # live connections

# Per camera device (not per IP): 120 photo uploads per minute
device_upload_limiter = RateLimiter(max_calls=120, window_seconds=60)