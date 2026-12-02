import logging
import time
from functools import lru_cache
from urllib.parse import quote

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

BATCH_SIZE = 100
MAX_ATTEMPTS = 3


class StorageError(Exception):
    """Raised with a safe, human-readable message (never contains secrets)."""


def _headers() -> dict[str, str]:
    key = get_settings().supabase_secret_key
    headers = {"apikey": key}
    # Legacy JWT-style keys also go in the Authorization header.
    # New "sb_secret_..." keys must only be sent as the apikey header.
    if not key.startswith("sb_"):
        headers["Authorization"] = f"Bearer {key}"
    return headers


def _base_url() -> str:
    return f"{get_settings().supabase_url}/storage/v1"


def _bucket() -> str:
    return quote(get_settings().supabase_storage_bucket, safe="")


def _new_client() -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(60.0, connect=10.0))


def _send(method: str, url: str, *, headers: dict[str, str] | None = None, **kwargs) -> httpx.Response:
    """Send a request, retrying network problems and 5xx answers a few times."""
    merged = {**_headers(), **(headers or {})}
    last_problem = "unknown problem"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            with _new_client() as client:
                response = client.request(method, url, headers=merged, **kwargs)
        except httpx.HTTPError as exc:
            last_problem = f"network error ({type(exc).__name__})"
        else:
            if response.status_code < 500:
                return response
            last_problem = f"status {response.status_code}"
        if attempt < MAX_ATTEMPTS:
            time.sleep(0.5 * attempt)
    raise StorageError(f"Storage is unavailable ({last_problem})")


def get_bucket_info() -> dict:
    settings = get_settings()
    url = f"{settings.supabase_url}/storage/v1/bucket/{settings.supabase_storage_bucket}"
    try:
        with httpx.Client(timeout=10) as client:
            response = client.get(url, headers=_headers())
    except httpx.HTTPError as exc:
        raise StorageError("Could not reach Supabase Storage") from exc

    if response.status_code in (401, 403):
        raise StorageError("Supabase rejected the secret key")
    if response.status_code == 404:
        raise StorageError(f"Bucket '{settings.supabase_storage_bucket}' was not found")
    if response.status_code >= 400:
        raise StorageError(f"Supabase Storage returned status {response.status_code}")
    return response.json()


class SupabaseStorage:
    """The only code that talks to Supabase Storage. Buckets stay private."""

    def upload(self, path: str, data: bytes, content_type: str) -> None:
        url = f"{_base_url()}/object/{_bucket()}/{quote(path, safe='/')}"
        response = _send(
            "POST", url, headers={"Content-Type": content_type, "x-upsert": "false"}, content=data
        )
        if response.status_code not in (200, 201):
            logger.error("Storage rejected an upload: status=%s body=%s", response.status_code, response.text[:200])
            raise StorageError(f"Storage rejected the upload (status {response.status_code})")

    def delete(self, paths: list[str]) -> None:
        for start in range(0, len(paths), BATCH_SIZE):
            chunk = paths[start : start + BATCH_SIZE]
            response = _send("DELETE", f"{_base_url()}/object/{_bucket()}", json={"prefixes": chunk})
            if response.status_code != 200:
                logger.error("Storage delete failed: status=%s body=%s", response.status_code, response.text[:200])
                raise StorageError(f"Storage could not delete files (status {response.status_code})")

    def sign(self, paths: list[str], expires_in: int, download_name: str | None = None) -> dict[str, str]:
        """Return {path: temporary URL}. Paths that cannot be signed are left out."""
        if not paths:
            return {}
        settings = get_settings()
        urls: dict[str, str] = {}
        for start in range(0, len(paths), BATCH_SIZE):
            chunk = paths[start : start + BATCH_SIZE]
            response = _send(
                "POST",
                f"{_base_url()}/object/sign/{_bucket()}",
                json={"expiresIn": expires_in, "paths": chunk},
            )
            if response.status_code != 200:
                logger.error("Storage signing failed: status=%s body=%s", response.status_code, response.text[:200])
                raise StorageError(f"Could not create temporary links (status {response.status_code})")
            for entry in response.json():
                signed = entry.get("signedURL") or entry.get("signedUrl")
                path = entry.get("path")
                if entry.get("error") or not signed or not path:
                    continue
                if signed.startswith("http"):
                    url = signed
                elif signed.startswith("/storage/v1"):
                    url = f"{settings.supabase_url}{signed}"
                else:
                    url = f"{_base_url()}{signed}"
                if download_name:
                    url += ("&" if "?" in url else "?") + f"download={quote(download_name, safe='')}"
                urls[path] = url
        return urls


@lru_cache
def get_storage() -> SupabaseStorage:
    return SupabaseStorage()