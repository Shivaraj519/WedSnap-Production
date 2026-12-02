import os
from pathlib import Path
from dotenv import load_dotenv

# Base directory of camera_bridge
BASE_DIR = Path(__file__).resolve().parent

# Load environment variables
load_dotenv(BASE_DIR / ".env")

# WedSnap backend
API_BASE_URL = os.getenv(
    "API_BASE_URL",
    "http://127.0.0.1:8000/api"
).rstrip("/")

# Device authentication
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN", "").strip()

# Android Debug Bridge
ADB_PATH = os.getenv("ADB_PATH", "").strip()
ANDROID_SERIAL = os.getenv("ANDROID_SERIAL", "").strip()

# Android camera folder
ANDROID_CAMERA_PATH = "/sdcard/DCIM/Camera"

# Local folders
DOWNLOADS_DIR = BASE_DIR / "downloads"
QUEUE_DIR = BASE_DIR / "queue"
LOGS_DIR = BASE_DIR / "logs"

# Persistent state
STATE_FILE = BASE_DIR / "state.json"
DSLR_STATE_FILE = BASE_DIR / "dslr_state.json"
DSLR_WATCH_FOLDER = Path(os.getenv("DSLR_WATCH_FOLDER", str(Path.home() / "Pictures" / "WedSnap-DSLR-Inbox"))).expanduser()

# Monitoring intervals
SCAN_INTERVAL = 5
HEARTBEAT_INTERVAL = 30

# Create required folders if missing
DOWNLOADS_DIR.mkdir(exist_ok=True)
QUEUE_DIR.mkdir(exist_ok=True)
LOGS_DIR.mkdir(exist_ok=True)