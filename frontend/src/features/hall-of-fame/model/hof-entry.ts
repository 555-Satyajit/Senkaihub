import type { PostShardResult } from "@/features/feed";
import type { HallOfFameEntry, HallOfFamePage } from "./apex-types";

export const PODIUM_SIZE = 3;

/** One entry as a card shows it, from the live post or, once that is gone, the snapshot. */
export interface HofCard {
  title: string;
  imageUrl: string;
  blurDataUrl: string;
  /** The warning on a blurred picture, or null when it isn't a spoiler. */
  spoiler: string | null;
  authorName: string;
  authorAvatar: string;
  /** Null when there is no profile to link to. */
  authorHref: string | null;
  /** Null when there is no post to open. */
  postHref: string | null;
}

export function hofCard({ post, snapshot, privateCreator }: HallOfFameEntry): HofCard {
  if (post) {
    return {
      title: post.title || "Untitled artwork",
      imageUrl: post.thumbnailUrl || post.imageUrl,
      blurDataUrl: post.blurDataUrl ?? "",
      spoiler: post.spoilerSafeFor ? `Spoiler: ${post.spoilerSafeFor}` : null,
      authorName: post.author.name,
      authorAvatar: post.author.avatar,
      authorHref: `/profile/${post.author.username}`,
      postHref: `/post/${post.id}`,
    };
  }
  return {
    title: snapshot.title || "Untitled artwork",
    imageUrl: snapshot.thumbnailUrl || snapshot.imageUrl,
    blurDataUrl: snapshot.blurDataUrl,
    spoiler: snapshot.isSpoiler ? "Spoiler" : null,
    authorName: privateCreator ? "Private creator" : snapshot.authorDisplayName || "Unknown artist",
    authorAvatar: privateCreator ? "" : snapshot.authorAvatarUrl,
    authorHref: null,
    postHref: null,
  };
}

/** The top 3 and the rest. Ranks keep their numbers: one can be missing after a review. */
export function splitPodium(entries: readonly HallOfFameEntry[]): {
  podium: HallOfFameEntry[];
  rest: HallOfFameEntry[];
} {
  const ranked = [...entries].sort((a, b) => a.rank - b.rank);
  return {
    podium: ranked.filter((entry) => entry.rank <= PODIUM_SIZE),
    rest: ranked.filter((entry) => entry.rank > PODIUM_SIZE),
  };
}

/** The page with a post's shard state replaced by what the server answered. */
export function withHofShardResult(
  page: HallOfFamePage,
  postId: string,
  result: PostShardResult,
): HallOfFamePage {
  if (!page.entries.some((entry) => entry.post?.id === postId)) return page;
  return {
    ...page,
    entries: page.entries.map((entry) =>
      entry.post?.id === postId
        ? {
            ...entry,
            post: { ...entry.post, isSharded: result.isSharded, likesCount: result.likesCount },
          }
        : entry,
    ),
  };
}
