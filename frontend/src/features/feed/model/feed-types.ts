import type { ApexChampion } from "@/features/hall-of-fame";
import type { components } from "@/lib/api/schema";

/** How the work was made; fixed after creation. Only originals and AI work in AI categories compete in The Apex. */
export type PostProvenance = NonNullable<components["schemas"]["FeedPostOut"]["provenance"]>;

export interface PostAuthor {
  name: string;
  username: string;
  avatar: string;
  verified?: boolean;
}

export type PostClan = components["schemas"]["ClanMiniOut"];

export type PostCategory =
  | "Fan Art"
  | "Cosplay"
  | "Manga Coloring"
  | "Anime Edit"
  | "Review"
  | "Clan War Entry"
  | "Clan Raid Strategy"
  | "Manga & Theory"
  | "Discussion";

export interface PostPollOption {
  id: string;
  text: string;
  votes: number;
}

export interface PostPoll {
  options: PostPollOption[];
  duration: string;
  totalVotes: number;
}

export interface PostItem {
  id: string;
  author: PostAuthor;
  /** The clan it was posted to. Missing for the public feed and for clans that aren't active. */
  clan?: PostClan | null;
  /** Only the clan's members see it; only its author once it was taken out of the clan. */
  isMembersOnly?: boolean;
  /** A clan war entry whose war has no results yet. */
  isSealed?: boolean;
  /** The episode or chapter after which it is safe to read, for a post in a spoiler vault. */
  unlockUnit?: number | null;
  title?: string;
  animeTitle: string;
  animeEpisode?: string;
  spoilerSafeFor?: string; // e.g. "Safe for Ep. 12+"
  category: PostCategory;
  caption: string;
  hashtags: string[];
  imageUrl: string;
  thumbnailUrl?: string;
  blurDataUrl?: string;
  poll?: PostPoll;
  likesCount: number;
  isSharded?: boolean;
  isBookmarked?: boolean;
  isApexGallery?: boolean;
  isBoosted?: boolean;
  apexChampion?: ApexChampion | null;
  provenance?: PostProvenance;
  /** The original's page, for a repost. */
  sourceUrl?: string;
  /** An admin reviewed the artist's proof and confirmed the work is theirs. */
  isVerifiedOc?: boolean;
  userVoteOptionId?: number | null;
  commentsCount: number;
  clanPointsEarned: number;
  timeAgo: string;
  viewsCount: string;
  /** Only set when the API provides real data; never synthesise it from the author. */
  topLikedBy?: {
    username: string;
    avatar: string;
  };
  otherLikesCount?: number;
  pinnedComment?: {
    user: string;
    text: string;
  };
}
