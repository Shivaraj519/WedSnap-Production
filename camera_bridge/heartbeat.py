import logging
import requests

from config import API_BASE_URL, DEVICE_TOKEN

logger = logging.getLogger(__name__)

HEARTBEAT_URL = f"{API_BASE_URL}/device/heartbeat"


class DeviceHeartbeat:

    def __init__(self):
        self.session = requests.Session()

        self.session.headers.update({
            "X-Device-Token": DEVICE_TOKEN
        })

    def send(self, pending=0, failed=0, uploading=False,
             adb_state="device", watch_folder_ok=True,
             bridge_version="0.1.0", last_error=None):

        payload = {
            "queue_pending": pending,
            "queue_failed": failed,
            "uploading": uploading,
            "adb_state": adb_state,
            "watch_folder_ok": watch_folder_ok,
            "bridge_version": bridge_version,
            "last_error": last_error
        }

        try:
            response = self.session.post(
                HEARTBEAT_URL,
                json=payload,
                timeout=15
            )

            response.raise_for_status()

            logger.info("Heartbeat successful.")

            return response.json()

        except requests.RequestException as error:
            logger.error("Heartbeat failed: %s", error)
            return None