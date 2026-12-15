import type { ApexChampion } from "@/features/hall-of-fame";

export interface PostAuthor {
  name: string;
  username: string;
  avatar: string;
  clan: string;
  clanBadgeColor: string;
  verified?: boolean;
}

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
