"use client";

import { ClanListSkeleton, ClanMessage } from "@/features/clans";
import { MatchResult } from "../components/MatchResult";
import { useWarFront } from "../hooks/use-war-front";
import { useWarResults } from "../hooks/use-wars";
import { warErrorMessage } from "../model/war-errors";
import { matchView } from "../model/war-view";

function WarResultsSection({ warId }: { warId: number }) {
  const results = useWarResults(warId);

  if (results.isPending) return <ClanListSkeleton label="Loading the latest results" />;
  if (!results.data) {
    return (
      <ClanMessage
        title="We couldn't load the latest results"
        text={warErrorMessage(results.error)}
        onRetry={() => void results.refetch()}
      />
    );
  }
  const { season, number, theme, matches } = results.data;
  return (
    <section
      aria-labelledby="latest-results-heading"
      className="flex min-w-0 flex-col gap-5 border-t border-border/50 pt-7"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2
          id="latest-results-heading"
          className="font-heading text-lg font-black tracking-tight text-foreground sm:text-xl"
        >
          Latest results
        </h2>
        <span className="text-xs font-medium text-muted-foreground">
          Season {season} · War {number} · {theme.title}
        </span>
      </div>
      <ul className="flex flex-col divide-y divide-border/50">
        {matches.map((match) => (
          <li key={match.id} className="py-6 first:pt-0 last:pb-0">
            <MatchResult match={matchView(match)} />
          </li>
        ))}
      </ul>
    </section>
  );
}

/** Every match of the last published war. */
export function LatestResultsContainer() {
  const front = useWarFront();

  if (front.isPending) return <ClanListSkeleton label="Loading the latest results" />;
  if (!front.data) {
    return (
      <ClanMessage
        title="We couldn't load the latest results"
        text={warErrorMessage(front.error)}
        onRetry={() => void front.refetch()}
      />
    );
  }
  const warId = front.data.schedule.last_results_war_id;
  if (warId === null) {
    return <ClanMessage title="No results yet" text="They appear here after the first clan war." />;
  }
  return <WarResultsSection warId={warId} />;
}
