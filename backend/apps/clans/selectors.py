from apps.clans.models import ClanMembership


def membership_of(user) -> ClanMembership | None:
    """The user's place in their clan; None when they have no clan or are signed out."""
    if user is None or not user.is_authenticated:
        return None
    return ClanMembership.objects.select_related("clan").filter(user=user).first()
