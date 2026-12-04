from datetime import datetime
from typing import Literal

from ninja import Schema


class MeOut(Schema):
    id: int
    username: str
    email: str
    avatar_url: str
    date_joined: datetime
    needs_onboarding: bool


class OnboardingIn(Schema):
    username: str
    avatar_url: str
    accept_terms: bool


class UsernameAvailabilityOut(Schema):
    available: bool
    reason: Literal["invalid", "not_allowed", "taken"] | None = None
