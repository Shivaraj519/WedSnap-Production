import subprocess
import logging
from pathlib import Path

from config import (
    ADB_PATH,
    ANDROID_SERIAL,
    ANDROID_CAMERA_PATH,
)

logger = logging.getLogger(__name__)


def run_adb(arguments: list[str], timeout: int = 60):
    """Execute an ADB command."""

    if not ADB_PATH:
        raise RuntimeError("ADB_PATH is not configured in .env")

    command = [ADB_PATH]

    if ANDROID_SERIAL:
        command.extend(["-s", ANDROID_SERIAL])

    command.extend(arguments)

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

        if result.returncode != 0:
            raise RuntimeError(
                result.stderr.strip() or "ADB command failed"
            )

        return result.stdout.strip()

    except subprocess.TimeoutExpired:
        raise RuntimeError("ADB command timed out")


def check_connection() -> bool:
    try:
        state = run_adb(["get-state"], timeout=10)
        if state == "device":
            return True
        return False
    except Exception:
        return False


def get_device_info() -> dict:
    """Retrieve basic Android device information."""

    if not check_connection():
        raise RuntimeError("Phone is not connected or authorized.")

    model = run_adb(["shell", "getprop", "ro.product.model"])
    manufacturer = run_adb(
        ["shell", "getprop", "ro.product.manufacturer"]
    )
    android_version = run_adb(
        ["shell", "getprop", "ro.build.version.release"]
    )

    return {
        "model": model,
        "manufacturer": manufacturer,
        "android_version": android_version,
        "serial": ANDROID_SERIAL,
    }


def list_camera_files() -> set[str]:
    """
    Return the paths of existing photos and videos
    in the Android DCIM/Camera folder.

    This function only lists files. It does not download them.
    """

    if not check_connection():
        raise RuntimeError("Android phone is not connected.")

    output = run_adb([
        "shell",
        "find",
        ANDROID_CAMERA_PATH,
        "-type",
        "f",
    ])

    files = set()

    for line in output.splitlines():
        remote_path = line.strip()

        if remote_path:
            files.add(remote_path)

    return files


def download_photo(remote_path: str, destination: Path) -> Path:
    """Download one selected photo from the phone."""

    if not check_connection():
        raise RuntimeError("Android phone is not connected.")

    destination.parent.mkdir(parents=True, exist_ok=True)

    run_adb([
        "pull",
        remote_path,
        str(destination),
    ], timeout=300)

    if not destination.exists():
        raise RuntimeError("Downloaded file was not found.")

    if destination.stat().st_size == 0:
        destination.unlink(missing_ok=True)
        raise RuntimeError("Downloaded file is empty.")

    logger.info("Downloaded: %s", destination.name)

    return destination