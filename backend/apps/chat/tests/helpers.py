from uuid import uuid4

from django.test import Client

from apps.chat.models import ChatMessage, ChatRoom
from apps.chat.room_services import create_main_room


class ChatApi:
    """Calls /api/chat as one user, or signed out when there is none."""

    def __init__(self, user=None):
        self.client = Client()
        if user is not None:
            self.client.force_login(user)

    def _call(self, method: str, path: str, data=None):
        kwargs = {} if data is None else {"data": data, "content_type": "application/json"}
        return getattr(self.client, method)(f"/api/chat/{path}", **kwargs)

    def rooms(self, clan):
        return self._call("get", f"clans/{clan.slug}/rooms")

    def create_room(self, clan, name="art", **data):
        return self._call("post", f"clans/{clan.slug}/rooms", {"name": name, **data})

    def update_room(self, room_id, **data):
        return self._call("patch", f"rooms/{room_id}", data)

    def archive_room(self, room_id):
        return self._call("delete", f"rooms/{room_id}")

    def messages(self, room_id, **params):
        return self.client.get(f"/api/chat/rooms/{room_id}/messages", params)

    def send(self, room_id, body="Hello", client_id=None, **data):
        data = {"body": body, "client_id": str(client_id or uuid4()), **data}
        return self._call("post", f"rooms/{room_id}/messages", data)

    def read(self, room_id, message_id):
        return self._call("post", f"rooms/{room_id}/read", {"message_id": message_id})

    def delete(self, message_id):
        return self._call("delete", f"messages/{message_id}")

    def report(self, message_id, reason="spam"):
        return self._call("post", f"messages/{message_id}/report", {"reason": reason})

    def mute(self, clan, user, hours=1):
        return self._call("put", f"clans/{clan.slug}/mutes/{user.username}", {"hours": hours})

    def unmute(self, clan, user):
        return self._call("delete", f"clans/{clan.slug}/mutes/{user.username}")


def main_room(clan) -> ChatRoom:
    """Factories create clans directly, so theirs is made when a test first asks for it."""
    return clan.chat_rooms.filter(is_main=True).first() or create_main_room(clan)


def make_room(clan, name="art", **fields) -> ChatRoom:
    return ChatRoom.objects.create(clan=clan, name=name, **fields)


def say(room, author, body="Hello", **fields) -> ChatMessage:
    """A saved message, without the rules for sending one."""
    return ChatMessage.objects.create(
        room=room, author=author, body=body, client_id=uuid4(), **fields
    )
