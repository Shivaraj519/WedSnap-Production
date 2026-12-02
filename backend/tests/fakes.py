from urllib.parse import quote

from app.services.storage import StorageError


class FakeStorage:
    """In-memory stand-in for Supabase Storage. Tests never touch the real bucket."""

    def __init__(self):
        self.objects: dict[str, tuple[bytes, str]] = {}
        self.deleted: list[str] = []
        self.upload_count = 0
        self.fail_uploads_after: int | None = None
        self.fail_signing = False
        self.fail_delete = False

    def upload(self, path, data, content_type):
        if self.fail_uploads_after is not None and self.upload_count >= self.fail_uploads_after:
            raise StorageError("simulated storage outage")
        self.objects[path] = (data, content_type)
        self.upload_count += 1

    def delete(self, paths):
        if self.fail_delete:
            raise StorageError("simulated delete failure")
        for path in paths:
            self.objects.pop(path, None)
            self.deleted.append(path)

    def sign(self, paths, expires_in, download_name=None):
        if self.fail_signing:
            raise StorageError("simulated signing failure")
        urls = {}
        for path in paths:
            if path in self.objects:
                url = f"https://fake.storage.test/{path}?token=abc&expires={expires_in}"
                if download_name:
                    url += f"&download={quote(download_name, safe='')}"
                urls[path] = url
        return urls