import json
import logging
import uuid
from datetime import datetime, timezone, timedelta

from config import STATE_FILE

logger = logging.getLogger(__name__)

BASE_RETRY_SECONDS = 5
MAX_RETRY_SECONDS = 300


class QueueManager:

    def __init__(self, state_file=None):
        self.state_file = state_file or STATE_FILE
        self.state = {
            "initialized": False,
            "known_files": [],
            "jobs": {}
        }
        self.load_state()

    def load_state(self):
        if self.state_file.exists():
            with open(self.state_file, "r", encoding="utf-8") as f:
                self.state = json.load(f)

        # Backward compatibility with existing queue files.
        self.state.setdefault("initialized", False)
        self.state.setdefault("known_files", [])
        self.state.setdefault("jobs", {})

        for job in self.state["jobs"].values():
            job.setdefault("attempts", 0)
            job.setdefault("next_retry_at", None)
            job.setdefault("last_error", None)
            job.setdefault("local_path", None)

    def save_state(self):
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        temp = self.state_file.with_suffix(".tmp")

        with open(temp, "w", encoding="utf-8") as f:
            json.dump(self.state, f, indent=4)

        temp.replace(self.state_file)

    def initialize_baseline(self, files):
        if self.state["initialized"]:
            return False

        self.state["known_files"] = sorted(files)
        self.state["initialized"] = True
        self.save_state()

        logger.info("Baseline established: %s files", len(files))
        return True

    def detect_new_files(self, files):
        if not self.state["initialized"]:
            self.initialize_baseline(files)
            return []

        known = set(self.state["known_files"])
        new_files = sorted(files - known)

        for remote_path in new_files:
            job_id = str(uuid.uuid4())

            self.state["jobs"][job_id] = {
                "remote_path": remote_path,
                "status": "pending",
                "local_path": None,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "attempts": 0,
                "next_retry_at": None,
                "last_error": None
            }

            known.add(remote_path)

        if new_files:
            self.state["known_files"] = sorted(known)
            self.save_state()

        return new_files

    def get_pending_jobs(self):
        now = datetime.now(timezone.utc)
        ready_jobs = []

        for job_id, job in self.state["jobs"].items():

            if job["status"] == "pending":
                ready_jobs.append((job_id, job))
                continue

            if job["status"] != "retry":
                continue

            retry_at = job.get("next_retry_at")

            if not retry_at:
                ready_jobs.append((job_id, job))
                continue

            try:
                retry_time = datetime.fromisoformat(retry_at)

                if retry_time.tzinfo is None:
                    retry_time = retry_time.replace(tzinfo=timezone.utc)

                if now >= retry_time:
                    ready_jobs.append((job_id, job))

            except ValueError:
                logger.warning(
                    "Invalid retry timestamp for job %s. Retrying now.",
                    job_id
                )
                ready_jobs.append((job_id, job))

        return ready_jobs

    def update_job(self, job_id, status, local_path=None, error=None):
        job = self.state["jobs"][job_id]

        job["status"] = status

        if local_path is not None:
            job["local_path"] = str(local_path)

        if error is not None:
            job["last_error"] = str(error)

        if status == "retry":
            job["attempts"] = job.get("attempts", 0) + 1

            delay = min(
                BASE_RETRY_SECONDS * (2 ** (job["attempts"] - 1)),
                MAX_RETRY_SECONDS
            )

            retry_time = datetime.now(timezone.utc) + timedelta(
                seconds=delay
            )

            job["next_retry_at"] = retry_time.isoformat()

            logger.warning(
                "Job %s scheduled for retry #%s in %s seconds.",
                job_id,
                job["attempts"],
                delay
            )

        else:
            job["next_retry_at"] = None

        if status == "uploaded":
            job["last_error"] = None

        self.save_state()

    def count_by_status(self, status):
        return sum(
            1
            for job in self.state["jobs"].values()
            if job["status"] == status
        )

    def get_job(self, job_id):
        return self.state["jobs"].get(job_id)
    def request_retry(self, client_job_ids):
        """Re-queue jobs the admin explicitly asked this bridge to retry."""
        changed = 0
        for client_job_id in client_job_ids or []:
            job = self.state["jobs"].get(str(client_job_id))
            if job and job.get("status") in {"failed", "retry"}:
                job["status"] = "pending"
                job["next_retry_at"] = None
                job["last_error"] = None
                changed += 1
        if changed:
            self.save_state()
        return changed
