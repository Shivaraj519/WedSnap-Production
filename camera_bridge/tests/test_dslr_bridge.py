import tempfile
import time
import unittest
from pathlib import Path

from dslr_main import file_is_stable, scan_folder
from queue_manager import QueueManager


class DSLRBridgeTests(unittest.TestCase):
    def test_folder_scan_filters_supported_files(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "photo.JPG").write_bytes(b"jpeg")
            (folder / "raw.CR3").write_bytes(b"raw")
            (folder / "notes.txt").write_text("ignore")
            names = {Path(item).name for item in scan_folder(folder)}
            self.assertEqual(names, {"photo.JPG"})

    def test_file_must_be_stable_before_upload(self):
        with tempfile.TemporaryDirectory() as temp:
            photo = Path(temp) / "capture.jpg"
            photo.write_bytes(b"first")
            observations = {}
            now = time.monotonic()
            self.assertFalse(file_is_stable(photo, observations, now))
            self.assertTrue(file_is_stable(photo, observations, now + 2.1))
            photo.write_bytes(b"second version")
            self.assertFalse(file_is_stable(photo, observations, now + 2.2))

    def test_queue_persists_and_admin_retry_requeues(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            inbox = root / "inbox"
            inbox.mkdir()
            state_file = root / "dslr_state.json"
            queue = QueueManager(state_file=state_file)
            self.assertTrue(queue.initialize_baseline(set()))
            photo = inbox / "capture.jpg"
            photo.write_bytes(b"jpeg")
            queue.detect_new_files({str(photo.resolve())})
            job_id, _ = queue.get_pending_jobs()[0]
            queue.update_job(job_id, "retry", error="offline")
            self.assertEqual(queue.request_retry([job_id]), 1)
            queue.update_job(job_id, "uploaded")
            restored = QueueManager(state_file=state_file)
            self.assertEqual(restored.count_by_status("uploaded"), 1)


if __name__ == "__main__":
    unittest.main()
