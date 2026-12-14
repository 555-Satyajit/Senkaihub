import factory
from django.utils import timezone

from apps.users.models import User


class UserFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = User

    username = factory.Sequence(lambda n: f"user{n}")
    email = factory.LazyAttribute(lambda u: f"{u.username}@example.com")
    password = factory.django.Password("password")
    # Write endpoints require onboarding; pass onboarded_at=None for a fresh sign-up.
    onboarded_at = factory.LazyFunction(timezone.now)
