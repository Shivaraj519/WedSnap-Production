import time
import logging
from pathlib import Path

from config import (
    SCAN_INTERVAL,
    HEARTBEAT_INTERVAL,
    DOWNLOADS_DIR,
    LOGS_DIR,
)

from android import (
    check_connection,
    get_device_info,
    list_camera_files,
    download_photo,
)

from queue_manager import QueueManager
from heartbeat import DeviceHeartbeat
from uploader import PhotoUploader


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(LOGS_DIR / "bridge.log"),
        logging.StreamHandler(),
    ],
)

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def process_jobs(queue, uploader):

    for job_id, job in queue.get_pending_jobs():

        remote_path = job["remote_path"]
        extension = Path(remote_path).suffix.lower()

        if extension not in SUPPORTED_EXTENSIONS:
            queue.update_job(
                job_id,
                "failed",
                error="Unsupported file type"
            )
            logger.warning("Skipped unsupported file: %s", remote_path)
            continue

        local_path = job.get("local_path")

        try:
            if not local_path or not Path(local_path).exists():

                filename = f"{job_id}{extension}"
                destination = DOWNLOADS_DIR / filename

                logger.info("Downloading: %s", remote_path)

                download_photo(remote_path, destination)

                local_path = destination

                queue.update_job(
                    job_id,
                    "pending",
                    local_path=local_path
                )

            logger.info("Uploading: %s", Path(local_path).name)

            result = uploader.upload_photo(
                Path(local_path),
                job_id
            )

            if result is True:

                queue.update_job(job_id, "uploaded")

                logger.info("Completed: %s", remote_path)

            elif result is False:

                queue.update_job(
                    job_id,
                    "failed",
                    error="Permanent upload failure"
                )

            else:

                queue.update_job(
                    job_id,
                    "retry",
                    error="Temporary upload failure"
                )

        except Exception as error:

            logger.exception("Processing failed: %s", remote_path)

            queue.update_job(
                job_id,
                "retry",
                error=str(error)
            )


def main():

    logger.info("Starting WedSnap Android Bridge")

    queue = QueueManager()
    heartbeat = DeviceHeartbeat()
    uploader = PhotoUploader()

    last_heartbeat = 0
    was_connected = False

    try:

        while True:

            connected = check_connection()

            if connected:

                if not was_connected:

                    logger.info(
                        "Android phone connected. Resuming monitoring."
                    )

                    try:
                        logger.info(
                            "Connected device: %s",
                            get_device_info()
                        )

                    except Exception as error:

                        logger.error(
                            "Could not read device information: %s",
                            error
                        )

                        time.sleep(SCAN_INTERVAL)
                        continue

                try:

                    current_files = list_camera_files()

                    if queue.initialize_baseline(current_files):

                        logger.info(
                            "Existing files ignored: %s",
                            len(current_files)
                        )

                    new_files = queue.detect_new_files(current_files)

                    for remote_path in new_files:

                        logger.info(
                            "New file detected: %s",
                            remote_path
                        )

                    process_jobs(queue, uploader)

                    was_connected = True

                except Exception as error:

                    logger.error(
                        "Phone monitoring error: %s",
                        error
                    )

                    was_connected = False

            else:

                if was_connected:

                    logger.warning(
                        "Phone disconnected. Waiting for reconnection..."
                    )

                was_connected = False

            if time.time() - last_heartbeat >= HEARTBEAT_INTERVAL:

                pending = (
                    queue.count_by_status("pending")
                    + queue.count_by_status("retry")
                )

                failed = queue.count_by_status("failed")

                heartbeat.send(
                    pending=pending,
                    failed=failed,
                    adb_state="device" if connected else "offline",
                    watch_folder_ok=connected,
                )

                last_heartbeat = time.time()

            time.sleep(SCAN_INTERVAL)

    except KeyboardInterrupt:

        logger.info("WedSnap Bridge stopped.")


if __name__ == "__main__":
    main()