import factory

from apps.clans.models import Clan, ClanMembership, ClanRole
from apps.users.tests.factories import UserFactory


class ClanFactory(factory.django.DjangoModelFactory):
    """An active clan with nobody in it."""

    class Meta:
        model = Clan

    name = factory.Sequence(lambda n: f"Test Clan {n}")
    slug = factory.Sequence(lambda n: f"test-clan-{n}")
    tag = factory.Sequence(lambda n: f"T{n}")


class ClanMembershipFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = ClanMembership

    clan = factory.SubFactory(ClanFactory)
    user = factory.SubFactory(UserFactory)
    role = ClanRole.MEMBER
