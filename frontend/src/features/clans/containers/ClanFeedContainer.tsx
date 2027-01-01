"use client";

import { useState } from "react";
import { Pin, PinOff, Unlink } from "lucide-react";
import { DropdownMenuItem, DropdownMenuSeparator } from "@/components/ui/dropdown-menu";
import {
  FeedPostCard,
  FeedPostSkeleton,
  useInfiniteFeed,
  useLoadMoreOnScroll,
  type PostItem,
} from "@/features/feed";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { ClanMessage } from "../components/ClanMessage";
import { runClanAction } from "../hooks/use-clan-actions";
import { usePinnedPosts, usePinPost, useRemoveClanPost } from "../hooks/use-clan-posts";
import type { ClanDetails } from "../model/clan";
import type { ClanConfirmation } from "../model/clan-confirmation";
import { removalText, withoutPinned } from "../model/clan-feed";

/** The clan's posts, pinned ones first. Give it a key per role: what one may see depends on it. */
export function ClanFeedContainer({ clan }: { clan: ClanDetails }) {
  const feed = useInfiniteFeed(clan.slug);
  const pins = usePinnedPosts(clan.slug);
  const pin = usePinPost(clan.slug);
  const remove = useRemoveClanPost(clan.slug);
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);
  const canLoadMore = feed.hasMore && !feed.isLoading && !feed.isLoadingMore;
  const sentinelRef = useLoadMoreOnScroll(feed.loadMore, canLoadMore);

  const isMember = clan.viewer.role !== null;
  const canModerate = clan.viewer.permissions.includes("moderate_content");
  const pinned = pins.data ?? [];
  const posts = withoutPinned(feed.posts, pinned);

  const askToRemove = (post: PostItem) =>
    setConfirmation({
      title: `Remove this post from ${clan.name}?`,
      text: removalText(post),
      confirmLabel: "Remove from clan",
      onConfirm: () =>
        runClanAction(async () => {
          await remove.mutateAsync(post.id);
          feed.removePost(post.id); // the feed isn't a React Query list
        }, "Removed from the clan."),
    });

  const officerItems = (post: PostItem, isPinned: boolean) =>
    canModerate && (
      <>
        <DropdownMenuSeparator />
        <DropdownMenuItem
          disabled={pin.isPending}
          onClick={() =>
            void runClanAction(
              () => pin.mutateAsync({ postId: post.id, pinned: !isPinned }),
              isPinned ? "Unpinned." : "Pinned to the top of the clan.",
            )
          }
        >
          {isPinned ? (
            <PinOff aria-hidden="true" className="mr-2" />
          ) : (
            <Pin aria-hidden="true" className="mr-2" />
          )}
          {isPinned ? "Unpin" : "Pin"}
        </DropdownMenuItem>
        <DropdownMenuItem variant="destructive" onClick={() => askToRemove(post)}>
          <Unlink aria-hidden="true" className="mr-2" />
          Remove from clan
        </DropdownMenuItem>
      </>
    );

  const card = (post: PostItem, isPinned: boolean, isFirst: boolean) => (
    <FeedPostCard
      key={post.id}
      post={post}
      priority={isFirst}
      variant="flat"
      hideClanLabel
      menuItems={officerItems(post, isPinned)}
      onPostUpdated={(updated) => {
        feed.updatePost(updated);
        if (isPinned) void pins.refetch();
      }}
      onPostRemoved={(postId) => {
        feed.removePost(postId);
        if (isPinned) void pins.refetch();
      }}
    />
  );

  return (
    <div className="flex w-full min-w-0 flex-col">
      {!clan.is_suspended && !isMember && (
        <p className="border-b border-border/60 py-3 text-sm text-muted-foreground">
          These are the clan’s public posts. Members see more.
        </p>
      )}

      {pins.isError && !pins.data && (
        <div className="py-4">
          <ClanMessage
            title="We couldn't load the pinned posts"
            onRetry={() => void pins.refetch()}
          />
        </div>
      )}
      {pinned.length > 0 && (
        <section aria-labelledby="clan-pinned" className="flex flex-col">
          <h2
            id="clan-pinned"
            className="flex items-center gap-1.5 border-b border-border/60 px-1 pt-2 pb-2 font-heading text-xs font-bold uppercase tracking-wide text-muted-foreground"
          >
            <Pin aria-hidden="true" className="size-3.5 text-accent" />
            Pinned
          </h2>
          {pinned.map((post, index) => card(post, true, index === 0))}
        </section>
      )}

      {feed.isLoading && (
        <div role="status" aria-label="Loading posts" className="flex flex-col gap-5 py-4">
          <FeedPostSkeleton />
          <FeedPostSkeleton />
        </div>
      )}
      {!feed.isLoading && feed.error && (
        <div className="py-4">
          <ClanMessage title="We couldn't load the clan's posts" onRetry={feed.retry} />
        </div>
      )}
      {!feed.isLoading && !feed.error && posts.length === 0 && pinned.length === 0 && !feed.hasMore && (
        <div className="py-6">
          <ClanMessage
            title="No posts to see yet"
            text={isMember && !clan.is_suspended ? "Be the first to post here." : "Its public posts will show up here."}
          />
        </div>
      )}
      {!feed.isLoading &&
        posts.map((post, index) => card(post, false, index === 0 && pinned.length === 0))}

      {feed.loadMoreError && (
        <div className="py-4">
          <ClanMessage title="We couldn't load more posts" onRetry={feed.retryLoadMore} />
        </div>
      )}
      {feed.isLoadingMore && (
        <div className="py-4">
          <FeedPostSkeleton />
        </div>
      )}
      <div ref={sentinelRef} className="h-4 w-full" aria-hidden="true" />

      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}
