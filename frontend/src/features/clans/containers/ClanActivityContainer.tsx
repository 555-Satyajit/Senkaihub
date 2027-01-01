"use client";

import { Button } from "@/components/ui/button";
import { formatTimeAgo } from "@/features/comments/model/comment-thread";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { useClanEvents } from "../hooks/use-clan-events";
import { clanErrorMessage } from "../model/clan-errors";
import { clanEventText } from "../model/clan-event-text";

/** What happened in the clan, newest first. */
export function ClanActivityContainer({ slug }: { slug: string }) {
  const query = useClanEvents(slug);

  if (query.isPending) return <ClanListSkeleton label="Loading activity" />;
  if (!query.data) {
    return (
      <ClanMessage
        title="We couldn't load the activity"
        text={clanErrorMessage(query.error)}
        onRetry={() => void query.refetch()}
      />
    );
  }
  const events = query.data.pages.flatMap((page) => page.items);
  if (events.length === 0) return <ClanMessage title="Nothing has happened yet" />;

  return (
    <div className="flex flex-col gap-4">
      <ol className="divide-y divide-border/30">
        {events.map((event) => (
          <li key={event.id} className="flex flex-wrap justify-between gap-x-4 gap-y-0.5 py-2.5 text-sm">
            <span className="min-w-0 break-words text-foreground">{clanEventText(event)}</span>
            <time dateTime={event.created_at} className="text-xs text-muted-foreground">
              {formatTimeAgo(event.created_at)}
            </time>
          </li>
        ))}
      </ol>
      {query.isFetchNextPageError && (
        <p role="alert" className="text-center text-sm text-muted-foreground">
          {clanErrorMessage(query.error)}
        </p>
      )}
      {query.hasNextPage && (
        <Button
          type="button"
          variant="outline"
          className="self-center"
          disabled={query.isFetchingNextPage}
          onClick={() => void query.fetchNextPage()}
        >
          {query.isFetchingNextPage ? "Loading…" : "Load more"}
        </Button>
      )}
    </div>
  );
}
