"use client";

import { useState } from "react";
import { ClanListSkeleton, ClanMessage } from "@/features/clans";
import { LeaderboardTable, PinnedStanding } from "../components/LeaderboardTable";
import { SeasonPicker } from "../components/SeasonPicker";
import { useInView } from "../hooks/use-in-view";
import { useLeaderboard } from "../hooks/use-wars";
import { pinnedRow } from "../model/leaderboard";
import { warErrorMessage } from "../model/war-errors";

/** The season's standings, with the viewer's own clan always in sight. */
export function LeaderboardContainer() {
  const [season, setSeason] = useState<number | null>(null);
  const ownRow = useInView();
  const board = useLeaderboard(season);

  if (board.isPending) return <ClanListSkeleton label="Loading the leaderboard" />;
  if (!board.data) {
    return (
      <ClanMessage
        title="We couldn't load the leaderboard"
        text={warErrorMessage(board.error)}
        onRetry={() => void board.refetch()}
      />
    );
  }
  const { season: shown, seasons, items, mine } = board.data;
  if (!shown) {
    return <ClanMessage title="No season yet" text="The first one starts with the first clan war." />;
  }
  const pinned = pinnedRow(items, mine, ownRow.isInView);
  return (
    <>
      <section aria-labelledby="standings-heading" className="flex min-w-0 flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2
            id="standings-heading"
            className="font-heading text-lg font-black tracking-tight text-foreground sm:text-xl"
          >
            {shown.status === "active" ? "This season" : "Final standings"}
          </h2>
          <SeasonPicker seasons={seasons} value={shown.number} onChange={setSeason} />
        </div>
        {items.length > 0 ? (
          <LeaderboardTable
            season={shown.number}
            items={items}
            mine={mine}
            ownRowRef={ownRow.ref}
          />
        ) : (
          <p className="py-6 text-sm text-muted-foreground">
            No results yet. Clans appear here after the season&apos;s first war.
          </p>
        )}
      </section>
      {pinned && <PinnedStanding row={pinned} />}
    </>
  );
}
