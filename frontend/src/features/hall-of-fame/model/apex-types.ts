import type { PostItem } from "@/features/feed/model/feed-types";
import type { components } from "@/lib/api/schema";

export type ApiApexChampion = components["schemas"]["ApexChampionOut"];
export type ApexPeriodType = ApiApexChampion["latest_period_type"];

export interface ApexChampion {
  count: ApiApexChampion["count"];
  bestRank: ApiApexChampion["best_rank"];
  latestPeriodType: ApexPeriodType;
  latestPeriodKey: ApiApexChampion["latest_period_key"];
}

export type ApexMainTab = "gallery" | "hall-of-fame";
export type ApexLane = "trending" | "top";

export interface ApexCategory {
  slug: string;
  name: string;
}

/** The gallery's Category of the Week. */
export interface ApexSpotlight {
  weekKey: string;
  category: ApexCategory;
  headline: string;
}

/** One page of the Art Gallery. Items are feed posts, so usePostActions works on them. */
export interface ApexGalleryPage {
  spotlight: ApexSpotlight | null;
  items: PostItem[];
  nextCursor: string | null;
}

/** What a winning post looked like when it won. Shown when the live post is gone. */
export interface HofSnapshot {
  postPublicId: string;
  title: string;
  thumbnailUrl: string;
  imageUrl: string;
  blurDataUrl: string;
  categorySlug: string;
  categoryName: string;
  authorUsername: string;
  authorDisplayName: string;
  authorAvatarUrl: string;
}

export interface HallOfFameEntry {
  rank: number;
  score: number;
  shards: number;
  comments: number;
  /** The live post; null when it was deleted or its author is now private. */
  post: PostItem | null;
  snapshot: HofSnapshot;
  postRemoved: boolean;
  privateCreator: boolean;
  awardedAt: string;
}

export interface HallOfFamePage {
  periodType: ApexPeriodType;
  periodKey: string;
  scope: string;
  entries: HallOfFameEntry[];
}

export interface HofPeriod {
  periodKey: string;
  entryCount: number;
}

export interface HofPeriodPage {
  items: HofPeriod[];
  nextCursor: string | null;
}

// --- Shapes of the sample data the current screens still render. ---

/** @deprecated Sample data only; removed in #35. */
export type ApexTimeframe = "daily" | "weekly" | "monthly";
/** @deprecated Sample data only; removed in #32. */
export type ArtCategory = "all" | "fan-art" | "manga" | "cosplay" | "edits";
/** @deprecated Sample data only; removed in #35. */
export type HallOfFameDiscipline = "all" | "fan-art" | "manga" | "anime-edits";

/** @deprecated Sample data only; removed in #32. */
export interface GalleryArtItem {
  id: string;
  title: string;
  aspectRatio: string;
  imageUrl: string;
  category: "fan-art" | "manga" | "cosplay" | "edits";
  animeSeries: string;
  author: {
    name: string;
    username: string;
    avatar: string;
    clan: string;
    clanColor: string;
  };
  shardsCount: number;
  commentsCount: number;
}

/** @deprecated Sample data only; removed in #35. */
export interface LegacyHallOfFameEntry {
  id: string;
  rank: number;
  discipline: "fan-art" | "manga" | "anime-edits";
  period: ApexTimeframe;
  title: string;
  animeSeries: string;
  imageUrl: string;
  creator: {
    name: string;
    username: string;
    avatar: string;
    clan: string;
    clanColor: string;
  };
  shardsCount: number;
  commentsCount: number;
  rankChange?: "up" | "down" | "same" | "new";
}
