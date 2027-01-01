from django.test import Client


class Api:
    """Calls /api/clans as one user, or signed out when there is none."""

    def __init__(self, user=None):
        self.client = Client()
        if user is not None:
            self.client.force_login(user)

    def _call(self, method: str, path: str, data=None):
        kwargs = {} if data is None else {"data": data, "content_type": "application/json"}
        return getattr(self.client, method)(f"/api/clans/{path}", **kwargs)

    def get(self, path: str = "", **params):
        return self.client.get(f"/api/clans/{path}", params)

    def post(self, path: str = "", data=None):
        return self._call("post", path, {} if data is None else data)

    def put(self, path: str, data=None):
        return self._call("put", path, {} if data is None else data)

    def patch(self, path: str, data):
        return self._call("patch", path, data)

    def delete(self, path: str, data=None):
        return self._call("delete", path, data)


def error(response) -> tuple[int, str]:
    return response.status_code, response.json()["code"]
