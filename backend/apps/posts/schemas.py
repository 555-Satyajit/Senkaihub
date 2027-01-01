from datetime import datetime
from typing import Literal
from uuid import UUID

from ninja import Field, Schema

from apps.clans.schemas import ClanMiniOut, LockedPostsOut

Provenance = Literal["original", "repost", "ai_assisted", "ai_generated"]
Audience = Literal["public", "clan", "sealed"]
# Only apps.wars seals a post.
NewPostAudience = Literal["public", "clan"]
ApexPeriodType = Literal["weekly", "monthly", "yearly"]


class ApexChampionOut(Schema):
    count: int
    best_rank: int
    latest_period_type: ApexPeriodType
    latest_period_key: str


class PostCategoryOut(Schema):
    id: int
    name: str
    slug: str
    is_gallery_eligible: bool = False
    # AI work competes in The Apex only in these.
    is_ai_category: bool = False
    # Posts in these may enter a clan war.
    is_war_eligible: bool = False


class PollOptionOut(Schema):
    id: int
    text: str
    votes_count: int = 0
    order: int


class PostAuthorOut(Schema):
    username: str
    display_name: str
    avatar_url: str


class ReplyToPreviewOut(Schema):
    id: int
    author_username: str
    content: str
    is_deleted: bool


class CommentOut(Schema):
    id: int
    author: PostAuthorOut
    content: str
    is_deleted: bool = False
    edited_at: datetime | None = None
    reply_count: int = 0
    like_count: int = 0
    is_sharded: bool = False
    reply_to: ReplyToPreviewOut | None = None
    created_at: datetime


class CommentCreateIn(Schema):
    content: str
    reply_to_id: int | None = None


class CommentUpdateIn(Schema):
    content: str


class CommentPageOut(Schema):
    items: list[CommentOut]
    next_cursor: str | None = None


class PostUpdateIn(Schema):
    title: str | None = None
    caption: str | None = None
    is_spoiler: bool | None = None
    include_in_gallery: bool | None = None


class PollVoteIn(Schema):
    option_id: int


class PollVoteOut(Schema):
    option_id: int
    total_votes: int
    options: list[PollOptionOut]


class ShardToggleOut(Schema):
    sharded: bool
    likes_count: int


class BookmarkToggleOut(Schema):
    bookmarked: bool


class FeedPostOut(Schema):
    public_id: UUID
    author: PostAuthorOut
    title: str
    caption: str
    category: PostCategoryOut
    # Null without a clan, and while the clan is suspended or after it disbanded.
    clan: ClanMiniOut | None = None
    audience: Audience = "public"
    # Set together for a post in a spoiler vault.
    vault_id: int | None = None
    unlock_unit: int | None = None
    image_url: str
    thumbnail_url: str = ""
    blur_data_url: str = ""
    is_spoiler: bool
    include_in_gallery: bool = False
    is_apex_gallery: bool = False
    is_boosted: bool = False
    apex_champion: ApexChampionOut | None = None
    provenance: Provenance = "original"
    source_url: str = ""
    is_verified_oc: bool = False
    spoiler_threshold: str
    poll_duration: str
    poll_options: list[PollOptionOut]
    likes_count: int
    comments_count: int
    views_count: int = 0
    is_sharded: bool = False
    is_bookmarked: bool = False
    user_vote_option_id: int | None = None
    created_at: datetime


class PostDetailOut(FeedPostOut):
    comments: list[CommentOut]


class PaginatedFeedOut(Schema):
    items: list[FeedPostOut]
    next_cursor: str | None = None


class VaultPostsOut(PaginatedFeedOut):
    locked: list[LockedPostsOut]


class ApexSpotlightOut(Schema):
    week_key: str
    category: PostCategoryOut
    headline: str


class ApexGalleryOut(Schema):
    spotlight: ApexSpotlightOut | None = None
    items: list[FeedPostOut]
    next_cursor: str | None = None


class HofSnapshotOut(Schema):
    post_public_id: str = ""
    title: str = ""
    thumbnail_url: str = ""
    image_url: str = ""
    blur_data_url: str = ""
    is_spoiler: bool
    category_slug: str = ""
    category_name: str = ""
    author_username: str = ""
    author_display_name: str = ""
    author_avatar_url: str = ""


class HofClanOut(Schema):
    slug: str | None  # null when the clan has no page any more
    name: str
    tag: str
    crest_url: str


class HallOfFameEntryOut(Schema):
    rank: int
    score: float
    shards: int
    comments: int
    post: FeedPostOut | None
    snapshot: HofSnapshotOut
    post_removed: bool = False
    private_creator: bool = False
    clan: HofClanOut | None = None  # the author's clan when they won
    awarded_at: datetime


class HallOfFameOut(Schema):
    period_type: ApexPeriodType
    period_key: str
    scope: str
    entries: list[HallOfFameEntryOut]


class HofPeriodOut(Schema):
    period_key: str
    entry_count: int


class HofPeriodPageOut(Schema):
    items: list[HofPeriodOut]
    next_cursor: str | None = None


class PostCreateIn(Schema):
    title: str
    caption: str = ""
    category_slug: str
    # The author's own clan, or nothing for the public feed. `audience="clan"` needs it.
    clan_slug: str | None = None
    audience: NewPostAudience = "public"
    # A spoiler vault, and the episode or chapter after which the post is safe. The vault decides
    # the clan and the audience, so those two can be left out.
    vault_id: int | None = None
    unlock_unit: int | None = None
    # A ready upload from /api/media/post-uploads: the only way to give a post an image.
    image_upload_id: UUID | None = None
    is_spoiler: bool = False
    include_in_gallery: bool = False
    provenance: Provenance = "original"
    source_url: str = ""
    spoiler_threshold: str = ""
    poll_options: list[str] | None = None
    poll_duration: str = "1 day"


class ProofIn(Schema):
    # Ready uploads from /api/media/proof-uploads.
    upload_ids: list[UUID] = Field(min_length=1, max_length=3)
    note: str = Field("", max_length=300)


class ProofOut(Schema):
    """What the author may see of their proof. The images stay between them and the admins."""

    status: Literal["pending", "approved", "rejected"]
    created_at: datetime
    reviewed_at: datetime | None = None


class ProofStateOut(Schema):
    proof: ProofOut | None = None


class PostOut(Schema):
    public_id: UUID
    title: str
    caption: str
    category: PostCategoryOut
    clan: ClanMiniOut | None = None
    audience: Audience = "public"
    vault_id: int | None = None
    unlock_unit: int | None = None
    image_url: str
    thumbnail_url: str = ""
    blur_data_url: str = ""
    is_spoiler: bool
    include_in_gallery: bool = False
    provenance: Provenance = "original"
    source_url: str = ""
    spoiler_threshold: str
    poll_duration: str
    poll_options: list[PollOptionOut]
    created_at: datetime
