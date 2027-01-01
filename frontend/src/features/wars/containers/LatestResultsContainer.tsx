"use client";

import { ClanListSkeleton, ClanMessage } from "@/features/clans";
import { MatchResult } from "../components/MatchResult";
import { WarCard } from "../components/WarCard";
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
    <WarCard
      title="Latest results"
      aside={
        <span className="text-xs text-muted-foreground">
          Season {season}, war {number} · {theme.title}
        </span>
      }
    >
      <ul className="flex flex-col divide-y divide-border/50">
        {matches.map((match) => (
          <li key={match.id} className="py-5 first:pt-0 last:pb-0">
            <MatchResult match={matchView(match)} />
          </li>
        ))}
      </ul>
    </WarCard>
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
