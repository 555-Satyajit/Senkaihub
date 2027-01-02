from datetime import date, datetime
from typing import Literal

from ninja import Field, Schema

from apps.posts.schemas import ApexChampionOut


class MeOut(Schema):
    """The caller themselves. The date of birth must not be in any other response."""

    id: int
    username: str
    email: str
    avatar_url: str
    date_joined: datetime
    date_of_birth: date | None
    needs_onboarding: bool
    needs_only_date_of_birth: bool
    erased_from: datetime | None  # the owner deleted it, and can keep it until then


class OnboardingIn(Schema):
    username: str
    avatar_url: str
    accept_terms: bool
    date_of_birth: date


class DateOfBirthIn(Schema):
    date_of_birth: date


class UsernameAvailabilityOut(Schema):
    available: bool
    reason: Literal["invalid", "not_allowed", "taken"] | None = None


class PublicArtistLinkOut(Schema):
    """A verified link as everyone sees it: never the code or the review status."""

    platform: Literal["pixiv", "x", "bluesky", "other"]
    handle: str
    profile_url: str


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
    apex_champion: ApexChampionOut | None = None
    is_verified_artist: bool
    artist_links: list[PublicArtistLinkOut]
    date_joined: datetime


class DeletionIn(Schema):
    confirm_username: str


class PersonOut(Schema):
    username: str
    display_name: str
    avatar_url: str


class PersonPageOut(Schema):
    items: list[PersonOut]
    next_cursor: str | None


class ProfileCardOut(PersonOut):
    """What everybody may see of an account, private or not."""

    is_private: bool
    is_requested: bool  # the viewer waits to be accepted


class ProfileUpdateIn(Schema):
    # Every field is optional but never nullable: an explicit null is a 422, not a 500.
    # Limits mirror the User model columns.
    display_name: str = Field(None, max_length=50)
    bio: str = Field(None, max_length=300)
    avatar_url: str = Field(None, max_length=255)
    banner_url: str = Field(None, max_length=500)
    is_private: bool = None


class ArtistLinkIn(Schema):
    profile_url: str


class ArtistLinkOut(Schema):
    """A link as its owner sees it, verification code included. Never return it to anyone else."""

    id: int
    platform: Literal["pixiv", "x", "bluesky", "other"]
    handle: str
    profile_url: str
    verification_code: str
    status: Literal["pending", "verified", "rejected"]
    created_at: datetime
