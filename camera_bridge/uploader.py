import logging
import mimetypes
import requests

from config import API_BASE_URL, DEVICE_TOKEN

logger = logging.getLogger(__name__)

UPLOAD_URL = f"{API_BASE_URL}/device/photos"


class PhotoUploader:

    def __init__(self):
        if not DEVICE_TOKEN:
            raise RuntimeError("DEVICE_TOKEN missing in .env")

        self.session = requests.Session()
        self.session.headers.update({
            "X-Device-Token": DEVICE_TOKEN
        })

    def upload_photo(self, file_path, job_id):

        mime_type, _ = mimetypes.guess_type(str(file_path))

        if not mime_type or mime_type != "image/jpeg" and mime_type != "image/png" and mime_type != "image/webp":
            logger.error("Unsupported image format: %s", file_path)
            return False

        headers = {
            "X-Client-Job-Id": job_id
        }

        try:
            with open(file_path, "rb") as photo:
                response = self.session.post(
                    UPLOAD_URL,
                    headers=headers,
                    files={
                        "file": (
                            file_path.name,
                            photo,
                            mime_type
                        )
                    },
                    timeout=(15, 180)
                )

            if response.status_code in (200, 201):
                logger.info("Photo uploaded: %s", file_path.name)
                return True

            if response.status_code in (400, 413, 415):
                logger.error("Permanent upload error: %s", response.text)
                return False

            logger.warning(
                "Temporary upload error: HTTP %s",
                response.status_code
            )
            return None

        except requests.RequestException as error:
            logger.error("Network error: %s", error)
            return None