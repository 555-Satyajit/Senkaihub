"use client";

import { Button } from "@/components/ui/button";
import { ClanListSkeleton, ClanMessage } from "@/features/clans";
import { WarCard } from "../components/WarCard";
import { WarHistoryList, WarRecord } from "../components/WarHistoryList";
import { useClanWars } from "../hooks/use-wars";
import { warErrorMessage } from "../model/war-errors";

/** The clan's record and past wars, for everybody. */
export function WarHistoryContainer({ slug }: { slug: string }) {
  const query = useClanWars(slug);

  if (query.isPending) return <ClanListSkeleton label="Loading past wars" />;
  if (!query.data) {
    return (
      <ClanMessage
        title="We couldn't load the past wars"
        text={warErrorMessage(query.error)}
        onRetry={() => void query.refetch()}
      />
    );
  }
  const [{ record, season }] = query.data.pages;
  const wars = query.data.pages.flatMap((page) => page.items);
  return (
    <WarCard title="Past wars">
      {wars.length === 0 ? (
        <p className="text-sm text-muted-foreground">This clan hasn&apos;t finished a war yet.</p>
      ) : (
        <>
          <WarRecord record={record} season={season} />
          <WarHistoryList wars={wars} />
        </>
      )}
      {query.isFetchNextPageError && (
        <p role="alert" className="text-sm text-muted-foreground">
          {warErrorMessage(query.error)}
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
    </WarCard>
  );
}
