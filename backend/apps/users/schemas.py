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


class ProfileOut(Schema):
    username: str
    display_name: str
    bio: str
    avatar_url: str
    banner_url: str
    is_private: bool
    shards_earned: int
    followers_count: int = 0
    following_count: int = 0
    is_following: bool = False
    date_joined: datetime


class ProfileUpdateIn(Schema):
    display_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    banner_url: str | None = None
    is_private: bool | None = None
