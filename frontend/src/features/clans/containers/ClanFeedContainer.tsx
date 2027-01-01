"use client";

import { useState } from "react";
import Link from "next/link";
import { Pin, PinOff, Plus, Unlink } from "lucide-react";
import { Button } from "@/components/ui/button";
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
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-5">
      {clan.is_suspended ? null : isMember ? (
        <Button
          size="lg"
          nativeButton={false}
          render={<Link href={`/create-post?clan=${encodeURIComponent(clan.slug)}`} />}
          className="self-start"
        >
          <Plus aria-hidden="true" />
          Post to the clan
        </Button>
      ) : (
        <p className="text-sm text-muted-foreground">
          These are the clan’s public posts. Members see more.
        </p>
      )}

      {pins.isError && !pins.data && (
        <ClanMessage
          title="We couldn't load the pinned posts"
          onRetry={() => void pins.refetch()}
        />
      )}
      {pinned.length > 0 && (
        <section aria-labelledby="clan-pinned" className="flex flex-col gap-5">
          <h2
            id="clan-pinned"
            className="flex items-center gap-1.5 font-heading text-sm font-bold text-foreground"
          >
            <Pin aria-hidden="true" className="size-4 text-accent" />
            Pinned
          </h2>
          {pinned.map((post, index) => card(post, true, index === 0))}
        </section>
      )}

      {feed.isLoading && (
        <div role="status" aria-label="Loading posts" className="flex flex-col gap-5">
          <FeedPostSkeleton />
          <FeedPostSkeleton />
        </div>
      )}
      {!feed.isLoading && feed.error && (
        <ClanMessage title="We couldn't load the clan's posts" onRetry={feed.retry} />
      )}
      {!feed.isLoading && !feed.error && posts.length === 0 && pinned.length === 0 && !feed.hasMore && (
        <ClanMessage
          title="No posts to see yet"
          text={isMember && !clan.is_suspended ? "Be the first to post here." : "Its public posts will show up here."}
        />
      )}
      {!feed.isLoading &&
        posts.map((post, index) => card(post, false, index === 0 && pinned.length === 0))}

      {feed.loadMoreError && (
        <ClanMessage title="We couldn't load more posts" onRetry={feed.retryLoadMore} />
      )}
      {feed.isLoadingMore && <FeedPostSkeleton />}
      <div ref={sentinelRef} className="h-4 w-full" aria-hidden="true" />

      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}
