"use client";

import { FeedPostCard, FeedPostSkeleton, useLoadMoreOnScroll } from "@/features/feed";
import { unitLabel, type SeriesKind } from "@/features/tracker";
import type { VaultPosts } from "../hooks/use-vault-posts";
import { clanErrorMessage } from "../model/clan-errors";
import { isNewlyUnlocked, type Reveal } from "../model/vault-view";
import { ClanMessage } from "./ClanMessage";

interface VaultPostListProps {
  kind: SeriesKind;
  list: VaultPosts;
  /** Set after progress went up: the posts that are new since then come in with an animation. */
  reveal: Reveal | null;
}

/** The posts the viewer has unlocked. */
export function VaultPostList({ kind, list, reveal }: VaultPostListProps) {
  const { posts, error, isLoading, isLoadMoreError } = list;
  const canLoadMore = list.hasMore && !list.isFetching && !isLoadMoreError;
  const sentinelRef = useLoadMoreOnScroll(list.loadMore, canLoadMore);

  return (
    <section aria-label="Unlocked posts" className="flex flex-col gap-5">
      {isLoading && (
        <div role="status" aria-label="Loading posts" className="flex flex-col gap-5">
          <FeedPostSkeleton />
          <FeedPostSkeleton />
        </div>
      )}
      {Boolean(error) && (
        <ClanMessage
          title="We couldn't load the posts"
          text={clanErrorMessage(error)}
          onRetry={list.retry}
        />
      )}
      {!isLoading && !error && posts.length === 0 && (
        <ClanMessage
          title={list.locked?.length ? "Nothing unlocked yet" : "No posts yet"}
          text={
            list.locked?.length
              ? "Posts show up here as your progress reaches them."
              : "Be the first to post in this vault."
          }
        />
      )}

      <div className="divide-y divide-border/40">
        {posts.map((post, index) => (
          <div
            key={post.id}
            className={`flex flex-col gap-2 py-4 first:pt-0 ${
              isNewlyUnlocked(post, reveal)
                ? "motion-safe:animate-in motion-safe:duration-500 motion-safe:fade-in motion-safe:slide-in-from-bottom-4"
                : ""
            }`}
          >
            {post.unlockUnit && (
              <p className="text-xs font-semibold text-accent">{unitLabel(kind, post.unlockUnit)}</p>
            )}
            <FeedPostCard
              post={post}
              variant="flat"
              hideClanLabel
              priority={index === 0}
              onPostUpdated={list.refresh}
              onPostRemoved={list.refresh}
            />
          </div>
        ))}
      </div>

      {isLoadMoreError && (
        <ClanMessage title="We couldn't load more posts" onRetry={list.loadMore} />
      )}
      {list.isLoadingMore && <FeedPostSkeleton />}
      <div ref={sentinelRef} className="h-4 w-full" aria-hidden="true" />
    </section>
  );
}
