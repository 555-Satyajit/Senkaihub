import factory

from apps.clans.models import Clan, ClanFocus, ClanMembership, ClanRole, ClanVault
from apps.tracker.tests.factories import SeriesFactory
from apps.users.tests.factories import UserFactory


class ClanFocusFactory(factory.django.DjangoModelFactory):
    """The tag with this slug; made the first time it is asked for."""

    class Meta:
        model = ClanFocus
        django_get_or_create = ("slug",)

    slug = "general"
    name = factory.LazyAttribute(lambda focus: focus.slug.replace("_", " ").capitalize())


class ClanFactory(factory.django.DjangoModelFactory):
    """An active clan with nobody in it."""

    class Meta:
        model = Clan

    name = factory.Sequence(lambda n: f"Test Clan {n}")
    slug = factory.Sequence(lambda n: f"test-clan-{n}")
    tag = factory.Sequence(lambda n: f"T{n}")
    focus = factory.SubFactory(ClanFocusFactory)  # focus__slug="art" for another one


class ClanMembershipFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ClanMembership

    clan = factory.SubFactory(ClanFactory)
    user = factory.SubFactory(UserFactory)
    role = ClanRole.MEMBER


def make_clan(leader=None, **fields) -> Clan:
    """A clan as the API would leave it: with a leader and a matching member count."""
    clan = ClanFactory(member_count=1, **fields)
    ClanMembershipFactory(clan=clan, role=ClanRole.LEADER, **({"user": leader} if leader else {}))
    return clan


def leader_of(clan: Clan):
    return clan.memberships.get(role=ClanRole.LEADER).user


def add_user(clan: Clan, role: str = ClanRole.MEMBER, **user_fields):
    """A new user already in the clan with this role."""
    user = UserFactory(**user_fields)
    ClanMembershipFactory(clan=clan, user=user, role=role)
    Clan.objects.filter(pk=clan.pk).update(member_count=clan.memberships.count())
    return user


class ClanVaultFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ClanVault

    clan = factory.SubFactory(ClanFactory)
    series = factory.SubFactory(SeriesFactory)
