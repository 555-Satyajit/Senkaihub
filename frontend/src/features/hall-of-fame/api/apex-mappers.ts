import { mapApiPostToPostItem } from "@/features/feed";
import type { components } from "@/lib/api/schema";
import type {
  ApexCategory,
  ApexGalleryPage,
  ApexSpotlight,
  HallOfFameEntry,
  HallOfFamePage,
  HofPeriodPage,
  HofSnapshot,
} from "../model/apex-types";

type Schemas = components["schemas"];
export type ApiPostCategory = Schemas["PostCategoryOut"];
export type ApiApexGallery = Schemas["ApexGalleryOut"];
export type ApiApexSpotlight = Schemas["ApexSpotlightOut"];
export type ApiHallOfFame = Schemas["HallOfFameOut"];
export type ApiHallOfFameEntry = Schemas["HallOfFameEntryOut"];
export type ApiHofSnapshot = Schemas["HofSnapshotOut"];
export type ApiHofPeriodPage = Schemas["HofPeriodPageOut"];

function mapCategory(raw: ApiPostCategory): ApexCategory {
  return { slug: raw.slug, name: raw.name };
}

/** The categories whose posts can enter the gallery, in the API's order. */
export function mapGalleryCategories(raw: readonly ApiPostCategory[]): ApexCategory[] {
  return raw.filter((category) => category.is_gallery_eligible).map(mapCategory);
}

function mapSpotlight(raw: ApiApexSpotlight): ApexSpotlight {
  return { weekKey: raw.week_key, category: mapCategory(raw.category), headline: raw.headline };
}

export function mapApexGallery(raw: ApiApexGallery): ApexGalleryPage {
  return {
    spotlight: raw.spotlight ? mapSpotlight(raw.spotlight) : null,
    items: raw.items.map(mapApiPostToPostItem),
    nextCursor: raw.next_cursor ?? null,
  };
}

function mapSnapshot(raw: ApiHofSnapshot): HofSnapshot {
  return {
    postPublicId: raw.post_public_id,
    title: raw.title,
    thumbnailUrl: raw.thumbnail_url,
    imageUrl: raw.image_url,
    blurDataUrl: raw.blur_data_url,
    isSpoiler: raw.is_spoiler,
    categorySlug: raw.category_slug,
    categoryName: raw.category_name,
    authorUsername: raw.author_username,
    authorDisplayName: raw.author_display_name,
    authorAvatarUrl: raw.author_avatar_url,
  };
}

function mapHallOfFameEntry(raw: ApiHallOfFameEntry): HallOfFameEntry {
  return {
    rank: raw.rank,
    score: raw.score,
    shards: raw.shards,
    comments: raw.comments,
    post: raw.post ? mapApiPostToPostItem(raw.post) : null,
    snapshot: mapSnapshot(raw.snapshot),
    postRemoved: raw.post_removed,
    privateCreator: raw.private_creator,
    awardedAt: raw.awarded_at,
  };
}

export function mapHallOfFame(raw: ApiHallOfFame): HallOfFamePage {
  return {
    periodType: raw.period_type,
    periodKey: raw.period_key,
    scope: raw.scope,
    entries: raw.entries.map(mapHallOfFameEntry),
  };
}

export function mapHofPeriods(raw: ApiHofPeriodPage): HofPeriodPage {
  return {
    items: raw.items.map((p) => ({ periodKey: p.period_key, entryCount: p.entry_count })),
    nextCursor: raw.next_cursor ?? null,
  };
}
