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
