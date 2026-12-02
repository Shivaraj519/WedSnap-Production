"""Folder-based DSLR bridge for Windows/macOS/Linux.

Canon EOS Utility (or another tethering application) saves JPEGs into a folder;
this process watches that folder and uploads completed files to WedSnap.
"""
from __future__ import annotations

import logging
import mimetypes
import os
import time
from pathlib import Path

from config import (
    DSLR_WATCH_FOLDER,
    HEARTBEAT_INTERVAL,
    LOGS_DIR,
    SCAN_INTERVAL,
    DSLR_STATE_FILE,
)
from heartbeat import DeviceHeartbeat
from queue_manager import QueueManager
from uploader import PhotoUploader

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
STABLE_SECONDS = 2.0


def configure_logging() -> logging.Logger:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(LOGS_DIR / "dslr_bridge.log", encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    return logging.getLogger("wedsnap.dslr")


def scan_folder(folder: Path) -> set[str]:
    if not folder.exists():
        folder.mkdir(parents=True, exist_ok=True)
    if not folder.is_dir():
        raise NotADirectoryError(f"DSLR watch path is not a folder: {folder}")
    return {
        str(path.resolve())
        for path in folder.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    }


def file_is_stable(path: Path, observations: dict[str, tuple[int, int, float]], now: float) -> bool:
    """Require unchanged size and mtime over multiple scans before upload."""
    try:
        stat = path.stat()
    except OSError:
        observations.pop(str(path), None)
        return False

    key = str(path.resolve())
    current = (stat.st_size, stat.st_mtime_ns)
    previous = observations.get(key)
    if previous is None or previous[:2] != current:
        observations[key] = (current[0], current[1], now)
        return False
    return stat.st_size > 0 and (now - previous[2]) >= STABLE_SECONDS


def process_jobs(queue: QueueManager, uploader: PhotoUploader, logger: logging.Logger) -> None:
    for job_id, job in queue.get_pending_jobs():
        source = Path(job["remote_path"])
        if source.suffix.lower() not in SUPPORTED_EXTENSIONS:
            queue.update_job(job_id, "failed", error="Unsupported image type")
            logger.warning("Skipped unsupported image: %s", source.name)
            continue
        if not source.exists():
            queue.update_job(job_id, "retry", error="Source photo is not available yet")
            continue
        mime_type, _ = mimetypes.guess_type(source.name)
        if mime_type not in {"image/jpeg", "image/png", "image/webp"}:
            queue.update_job(job_id, "failed", error="Unsupported image MIME type")
            continue
        try:
            logger.info("Uploading DSLR photo: %s (%s bytes)", source.name, source.stat().st_size)
            result = uploader.upload_photo(source, job_id)
            if result is True:
                queue.update_job(job_id, "uploaded")
                logger.info("Completed DSLR photo: %s", source.name)
            elif result is False:
                queue.update_job(job_id, "failed", error="Permanent upload failure")
            else:
                queue.update_job(job_id, "retry", error="Temporary upload failure")
        except Exception as exc:  # keep the watcher alive if one file fails
            logger.exception("DSLR upload failed for %s", source.name)
            queue.update_job(job_id, "retry", error=str(exc))


def main() -> None:
    logger = configure_logging()
    watch_folder = Path(os.path.expandvars(str(DSLR_WATCH_FOLDER))).expanduser().resolve()
    if not os.getenv("DEVICE_TOKEN", "").strip():
        raise RuntimeError("DEVICE_TOKEN is missing. Create/register a DSLR device in WedSnap Admin and configure camera_bridge/.env.")

    logger.info("Starting WedSnap DSLR Bridge")
    logger.info("Watching folder: %s", watch_folder)
    logger.info("Supported formats: JPEG, PNG, WebP. Canon RAW files are not uploaded by this bridge.")

    queue = QueueManager(state_file=DSLR_STATE_FILE)
    heartbeat = DeviceHeartbeat()
    uploader = PhotoUploader()
    stable_observations: dict[str, tuple[int, int, float]] = {}
    last_heartbeat = 0.0

    try:
        while True:
            try:
                current_files = scan_folder(watch_folder)
                if queue.initialize_baseline(current_files):
                    logger.info("Initial baseline established; existing photos ignored: %s", len(current_files))

                now = time.monotonic()
                ready_files = {
                    path for path in current_files
                    if file_is_stable(Path(path), stable_observations, now)
                }
                new_files = queue.detect_new_files(ready_files)
                for path in new_files:
                    logger.info("New completed DSLR photo detected: %s", Path(path).name)
                process_jobs(queue, uploader, logger)
                folder_ok = True
                last_error = None
            except Exception as exc:
                logger.exception("DSLR folder monitoring error")
                folder_ok = False
                last_error = str(exc)[:300]

            if time.monotonic() - last_heartbeat >= HEARTBEAT_INTERVAL:
                pending = queue.count_by_status("pending") + queue.count_by_status("retry")
                failed = queue.count_by_status("failed")
                heartbeat_result = heartbeat.send(
                    pending=pending,
                    failed=failed,
                    uploading=False,
                    adb_state="not_applicable",
                    watch_folder_ok=folder_ok,
                    bridge_version="0.2.0-dslr",
                    last_error=last_error,
                )
                if heartbeat_result:
                    retry_ids = heartbeat_result.get("retry_client_job_ids", [])
                    retried = queue.request_retry(retry_ids)
                    if retried:
                        logger.info("Admin requested retry for %s DSLR upload(s).", retried)
                last_heartbeat = time.monotonic()
            time.sleep(SCAN_INTERVAL)
    except KeyboardInterrupt:
        logger.info("WedSnap DSLR Bridge stopped by user.")


if __name__ == "__main__":
    main()
