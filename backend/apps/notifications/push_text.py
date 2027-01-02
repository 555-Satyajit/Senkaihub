"""What a popup says and opens.

The same sentences and links as frontend/src/features/notifications/model/notification-view.ts:
change both together.
"""

from urllib.parse import quote

from apps.notifications.models import Notification

Kind = Notification.Kind

# A push may hold 4 KB in all, and a popup shows two or three lines.
MAX_NAME = 80
MAX_TITLE = 120

ROLE_NAMES = {"co_leader": "a co-leader", "officer": "an officer", "member": "a member"}
REMOVAL_REASONS = {
    "offensive": "offensive content",
    "politics_religion": "politics or religion",
    "harassment": "harassment",
    "spam": "spam",
}
WAR_OUTCOMES = {
    "win": "won its clan war!",
    "loss": "lost its clan war",
    "draw": "drew its clan war",
    "bye": "got a point for its war without an opponent",
}


def hidden_push_text(notification_id: int) -> dict:
    """The same for somebody who hides details. Even a link to a profile or clan has its name in
    it, so this one leads to a page that looks up the real one."""
    return {
        "title": "SenkaiHub",
        "body": "You have a new notification",
        "url": f"/notifications/open/{notification_id}",
    }


def push_text(notification: dict) -> dict:
    """{"title", "body", "url"} for one notification as the selectors return it.

    Parts that are None were hidden or deleted meanwhile. `url` is a path on the site, or None
    when there is nothing left to open.
    """
    kind, actor, clan = notification["kind"], notification["actor"], notification["clan"]
    person = (actor["display_name"] or actor["username"]) if actor else "Someone"
    clan_url = f"/clan/{clan['slug']}" if clan and clan["slug"] else None

    match kind:
        case Kind.FOLLOW:
            url = f"/profile/{actor['username']}" if actor else None
            return _text(person, "started following you", url)
        case Kind.FOLLOW_REQUEST:
            url = "/settings?section=private" if actor else None
            return _text(person, "asked to follow you", url)
        case Kind.COMMENT:
            return _about_post(person, "commented on your post", notification["post"])
        case Kind.REPLY:
            return _about_post(person, "replied to you on", notification["post"])
        case Kind.CLAN_APPLICATION:
            name = _shorten(clan["name"], MAX_NAME) if clan else "your clan"
            return _text(person, f"asked to join {name}", _tab(clan_url, "manage"))
        case Kind.CLAN_INVITED:
            name = _shorten(clan["name"], MAX_NAME) if clan else "a clan"
            code = notification["invite_code"]
            url = f"/invite/{quote(code, safe='')}" if clan and code else None
            return _text(person, f"invited you to join {name}", url)
        case Kind.REPORT_DECIDED:
            outcome = (
                "agreed with your report"
                if notification["is_upheld"]
                else "found nothing against the rules in what you reported"
            )
            return _text("SenkaiHub", outcome, None)
        case Kind.CONTENT_REMOVED:
            why = REMOVAL_REASONS.get(notification["reason"], "breaking the community guidelines")
            return _text(
                "SenkaiHub",
                f"removed your {notification['about']} for {why}. You can appeal through Support",
                "/support",
            )
        case Kind.EXPORT_READY:
            return _text("SenkaiHub", "has your data ready to download", "/settings?section=data")
        case _:
            text, url = _from_clan(notification, clan_url)
            return _text(clan["name"] if clan else "A clan", text, url)


def _from_clan(notification: dict, clan_url: str | None) -> tuple[str, str | None]:
    wars_url = _tab(clan_url, "wars")
    match notification["kind"]:
        case Kind.CLAN_ACCEPTED:
            return "accepted your application. Welcome!", clan_url
        case Kind.CLAN_REJECTED:
            return "turned down your application", clan_url
        case Kind.CLAN_ROLE_CHANGED:
            role = ROLE_NAMES.get(notification["role"], "something new")
            return f"made you {role}", clan_url
        case Kind.CLAN_KICKED:
            return "removed you from the clan", clan_url
        case Kind.CLAN_LEADER_CHANGED:
            is_new_leader = notification["is_new_leader"]
            return "is yours to lead now" if is_new_leader else "has a new leader", clan_url
        case Kind.CLAN_DISBANDED:
            return "was disbanded", None
        case Kind.WAR_MATCHED:
            if notification["has_bye"]:
                return "has no opponent in this clan war and gets a point for it", wars_url
            return "has an opponent in this clan war. Time to draw!", wars_url
        case Kind.WAR_CANCELLED:
            return "has no war this week: it was cancelled", wars_url
        case Kind.WAR_RESULT:
            outcome = WAR_OUTCOMES.get(notification["war_outcome"], "finished its clan war")
            return outcome, wars_url
    raise ValueError(f"No push text for {notification['kind']}")


def _about_post(person: str, text: str, post: dict | None) -> dict:
    if post and post["title"]:
        text = f"{text} “{_shorten(post['title'], MAX_TITLE)}”"
    return _text(person, text, f"/post/{post['public_id']}" if post else None)


def _text(subject: str, text: str, url: str | None) -> dict:
    return {"title": _shorten(subject, MAX_NAME), "body": text, "url": url}


def _tab(clan_url: str | None, tab: str) -> str | None:
    return clan_url and f"{clan_url}?tab={tab}"


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else f"{text[: limit - 1].rstrip()}…"
