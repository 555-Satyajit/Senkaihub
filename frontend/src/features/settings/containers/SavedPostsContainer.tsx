"use client";

import { Button } from "@/components/ui/button";
import { ClanMessage } from "@/features/clans";
import { FeedPostCard, FeedPostSkeleton, useSavedPosts } from "@/features/feed";
import { privacyErrorMessage } from "@/features/privacy";

/** "Saved posts" on the settings page. Taking the bookmark off a post takes it out of the list. */
export function SavedPostsContainer() {
  const saved = useSavedPosts();

  if (saved.isPending) {
    return (
      <div role="status" aria-label="Loading saved posts" className="flex flex-col gap-5">
        <FeedPostSkeleton />
        <FeedPostSkeleton />
      </div>
    );
  }
  if (!saved.data) {
    return (
      <ClanMessage
        title="We couldn't load your saved posts"
        text={privacyErrorMessage(saved.error)}
        onRetry={() => void saved.refetch()}
      />
    );
  }
  if (saved.posts.length === 0 && !saved.hasNextPage) {
    return (
      <ClanMessage
        title="No saved posts"
        text="Use the bookmark under a post to find it here again."
      />
    );
  }
  return (
    <div className="flex flex-col gap-5">
      {saved.posts.map((post) => (
        <FeedPostCard
          key={post.id}
          post={post}
          onPostUpdated={saved.update}
          onPostRemoved={saved.remove}
          onPostBookmarked={(postId, isBookmarked) => {
            if (!isBookmarked) saved.remove(postId);
          }}
        />
      ))}
      {saved.isFetchNextPageError && (
        <p role="alert" className="text-center text-sm text-muted-foreground">
          {privacyErrorMessage(saved.error)}
        </p>
      )}
      {saved.hasNextPage && (
        <Button
          type="button"
          variant="outline"
          className="self-center"
          disabled={saved.isFetchingNextPage}
          onClick={() => void saved.fetchNextPage()}
        >
          {saved.isFetchingNextPage ? "Loading…" : "Load more"}
        </Button>
      )}
    </div>
  );
}
