from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client


class TrackerApi:
    """Calls /api/tracker as one user, or signed out when there is none."""

    def __init__(self, user=None):
        self.client = Client()
        if user is not None:
            self.client.force_login(user)

    def search(self, **params):
        return self.client.get("/api/tracker/series", params)

    def progress(self):
        return self.client.get("/api/tracker/me/progress")

    def save(self, series_id: int, unit):
        return self.client.put(
            f"/api/tracker/me/progress/{series_id}", {"unit": unit}, content_type="application/json"
        )

    def delete(self, series_id: int):
        return self.client.delete(f"/api/tracker/me/progress/{series_id}")

    def read_list(self, data: bytes | str, **options):
        data = data.encode() if isinstance(data, str) else data
        file = SimpleUploadedFile("list.csv", data)
        return self.client.post("/api/tracker/me/import/read", {"file": file, **options})

    def import_list(self, entries: dict[int, int], *, dry_run: bool = False):
        rows = [{"series_id": series_id, "unit": unit} for series_id, unit in entries.items()]
        return self.client.post(
            "/api/tracker/me/import",
            {"entries": rows, "dry_run": dry_run},
            content_type="application/json",
        )
