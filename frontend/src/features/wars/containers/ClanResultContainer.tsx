"use client";

import { ClanListSkeleton, ClanMessage } from "@/features/clans";
import { MatchResult } from "../components/MatchResult";
import { WarCard } from "../components/WarCard";
import { useWarResults } from "../hooks/use-wars";
import { warErrorMessage } from "../model/war-errors";
import { lastMatchOf } from "../model/war-view";

/** This clan's match in the last published war. Nothing when it wasn't part of it. */
export function ClanResultContainer({ slug, warId }: { slug: string; warId: number }) {
  const results = useWarResults(warId);

  if (results.isPending) return <ClanListSkeleton label="Loading the last results" />;
  if (!results.data) {
    return (
      <ClanMessage
        title="We couldn't load the last results"
        text={warErrorMessage(results.error)}
        onRetry={() => void results.refetch()}
      />
    );
  }
  const match = lastMatchOf(results.data, slug);
  if (!match) return null;
  const { season, number, theme } = results.data;
  return (
    <WarCard
      title="Last results"
      aside={
        <span className="text-xs text-muted-foreground">
          Season {season}, war {number} · {theme.title}
        </span>
      }
    >
      <MatchResult match={match} />
    </WarCard>
  );
}
