"""Safe connection diagnostics for WedSnap. Prints NO passwords or keys."""
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.services.storage import _headers  # noqa: E402

EXPECTED_TABLES = (
    "admin_users",
    "weddings",
    "camera_devices",
    "photos",
    "upload_jobs",
    "face_search_requests",
    "audit_logs",
)


def redact(message: str, secrets: list) -> str:
    for secret in secrets:
        if secret:
            message = message.replace(secret, "***")
    return message


def check_storage(settings) -> None:
    print("=== STORAGE ===")
    host = urlparse(settings.supabase_url).hostname or ""
    print(f"Project reference in SUPABASE_URL: {host.split('.')[0]}")
    print(f"Bucket name expected: '{settings.supabase_storage_bucket}'")
    try:
        response = httpx.get(
            f"{settings.supabase_url}/storage/v1/bucket",
            headers=_headers(),
            timeout=10,
        )
    except httpx.HTTPError as exc:
        print(f"FAIL: could not reach Supabase ({type(exc).__name__})")
        return
    if response.status_code != 200:
        print(f"FAIL: Supabase answered with status {response.status_code}")
        print(response.text[:200])
        return

    buckets = response.json()
    if not buckets:
        print("This project has NO buckets. The bucket was probably created in a different project.")
        return
    print("Buckets that exist in this project:")
    for bucket in buckets:
        print(f"  - '{bucket.get('name')}'  public={bucket.get('public')}")
    names = [bucket.get("name") for bucket in buckets]
    if settings.supabase_storage_bucket in names:
        print("OK: the expected bucket exists.")
    else:
        print("MISSING: no bucket has exactly the expected name.")


def check_database(settings) -> None:
    print("\n=== DATABASE ===")
    secrets = [settings.supabase_secret_key]
    try:
        url = make_url(settings.sqlalchemy_database_url)
    except Exception:
        print("FAIL: DATABASE_URL could not be parsed. Check for stray brackets or spaces.")
        return

    secrets.append(url.password)
    host = url.host or ""
    username = url.username or ""
    password = url.password or ""
    print(f"user: {username}")
    print(f"host: {host}")
    print(f"port: {url.port}")
    print(f"database: {url.database}")

    if "[" in password or "]" in password:
        print("WARNING: password contains [ or ]. Remove the brackets from the placeholder.")
    if any(ch in password for ch in "@:/?# %"):
        print("WARNING: password contains special characters. Reset it to letters and numbers only.")
    if host.startswith("db.") and host.endswith(".supabase.co"):
        print("WARNING: this is the DIRECT host (IPv6 only). Use the Session pooler string instead.")
    if "pooler.supabase.com" in host and "." not in username:
        print("WARNING: pooler usernames look like postgres.<project-ref>, not just 'postgres'.")

    try:
        engine = create_engine(url, connect_args={"connect_timeout": 10})
        with engine.connect() as connection:
            connection.execute(text("select 1"))
            found = connection.execute(
                text(
                    "select count(*) from information_schema.tables "
                    "where table_schema = 'public' and table_name = any(:names)"
                ),
                {"names": list(EXPECTED_TABLES)},
            ).scalar_one()
        print(f"OK: connected. Tables found: {found} of {len(EXPECTED_TABLES)}")
    except Exception as exc:
        print(f"FAIL: {type(exc).__name__}")
        print(redact(str(exc), secrets)[:600])


def main() -> None:
    try:
        settings = get_settings()
    except Exception as exc:
        print("FAIL: could not load backend/.env")
        errors = getattr(exc, "errors", None)
        if errors:
            for error in errors():
                print(f"  - {error['loc']}: {error['msg']}")
        return
    check_storage(settings)
    check_database(settings)


if __name__ == "__main__":
    main()