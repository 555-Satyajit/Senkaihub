"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  ClanConfirmDialog,
  ClanListSkeleton,
  ClanMessage,
  runClanAction,
  useClan,
  type ClanConfirmation,
} from "@/features/clans";
import { LeaderboardTable } from "../components/LeaderboardTable";
import { MatchResult } from "../components/MatchResult";
import { WarCountdown } from "../components/WarCountdown";
import { WarMatchRow } from "../components/WarMatchRow";
import { WarStatusCard } from "../components/WarStatusCard";
import { useTimeLeft, useWarFront } from "../hooks/use-war-front";
import {
  useClanWars,
  useLeaderboard,
  useRegisterClan,
  useWarResults,
  useWithdrawClan,
} from "../hooks/use-wars";
import { localTime, nextChangeAt } from "../model/war-clock";
import { WAR_ERROR_OVERRIDES, warErrorMessage } from "../model/war-errors";
import { lastMatchOf, OUTCOME_LABELS, PHASE_LABELS, warFrontView } from "../model/war-view";
import { WarEntriesContainer } from "./WarEntriesContainer";

type WarFilter = "all" | "ongoing" | "past";
type SelectedWar =
  | { kind: "ongoing"; season: number; label: string }
  | { kind: "past"; warId: number; season: number; label: string; theme: string };

function SeasonStandings({ season }: { season: number }) {
  const board = useLeaderboard(season);
  if (board.isPending) return <ClanListSkeleton label="Loading leaderboard" />;
  if (!board.data) {
    return (
      <ClanMessage
        title="We couldn't load the leaderboard"
        text={warErrorMessage(board.error)}
        onRetry={() => void board.refetch()}
      />
    );
  }
  if (board.data.items.length === 0) {
    return (
      <p className="py-6 text-sm text-muted-foreground">
        No standings yet. Clans appear after the season&apos;s first published war.
      </p>
    );
  }
  return (
    <LeaderboardTable
      season={board.data.season?.number ?? season}
      items={board.data.items}
      mine={board.data.mine}
      ownRowRef={() => {}}
    />
  );
}

function PastWarDetail({ slug, warId }: { slug: string; warId: number }) {
  const results = useWarResults(warId);
  if (results.isPending) return <ClanListSkeleton label="Loading match results" />;
  if (!results.data) {
    return (
      <ClanMessage
        title="We couldn't load this war"
        text={warErrorMessage(results.error)}
        onRetry={() => void results.refetch()}
      />
    );
  }
  const match = lastMatchOf(results.data, slug);
  if (!match) {
    return <p className="py-6 text-sm text-muted-foreground">No match found for this clan.</p>;
  }
  return <MatchResult match={match} />;
}

/** A clan page's Wars tab: borderless Apple TV-style list of ongoing and past wars with drill-down. */
export function WarFrontContainer({ slug }: { slug: string }) {
  const clanData = useClan(slug).data;
  const clanName = clanData?.name ?? "This clan";
  const clanBannerInfo = {
    slug,
    name: clanName,
    tag: clanData?.tag ?? "",
    crest_url: clanData?.crest_url ?? "",
    banner_url: clanData?.banner_url ?? "",
  };
  const front = useWarFront();
  const history = useClanWars(slug);
  const timeLeft = useTimeLeft(front);
  const register = useRegisterClan();
  const withdraw = useWithdrawClan();
  const [filter, setFilter] = useState<WarFilter>("all");
  const [selected, setSelected] = useState<SelectedWar | null>(null);
  const [detailTab, setDetailTab] = useState<"overview" | "leaderboard">("overview");
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);

  if (front.isPending || history.isPending) return <ClanListSkeleton label="Loading clan wars" />;
  if (!front.data) {
    return (
      <ClanMessage
        title="We couldn't load the clan war"
        text={warErrorMessage(front.error)}
        onRetry={() => void front.refetch()}
      />
    );
  }

  const { war } = front.data;
  const view = warFrontView(war, slug, clanName);
  const hasOngoing = Boolean(war && view.phase !== "none");
  const pastItems = history.data?.pages.flatMap((page) => page.items) ?? [];
  const season = history.data?.pages[0]?.season ?? null;

  const openWar = (next: SelectedWar) => {
    setDetailTab("overview");
    setSelected(next);
  };

  const askToWithdraw = () =>
    setConfirmation({
      title: `Withdraw ${clanName} from this war?`,
      text: "You can register again until registration closes.",
      confirmLabel: "Withdraw",
      onConfirm: () =>
        runClanAction(
          () => withdraw.mutateAsync(),
          "Your clan isn't registered any more",
          WAR_ERROR_OVERRIDES,
        ),
    });

  // Drill-down detail screen for one clicked war (ongoing or past)
  if (selected) {
    return (
      <div className="mx-auto flex w-full max-w-3xl min-w-0 flex-col gap-4 pt-1">
        <div className="flex items-center gap-2.5 border-b border-border/50 pb-3">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label="Back to Wars"
            onClick={() => setSelected(null)}
            className="rounded-full text-muted-foreground hover:bg-secondary hover:text-foreground"
          >
            <ArrowLeft aria-hidden="true" className="size-4" />
          </Button>
          <div className="min-w-0">
            <h2 className="truncate font-heading text-lg font-bold tracking-tight text-foreground">
              {selected.label}
            </h2>
            {selected.kind === "past" && (
              <p className="truncate text-xs text-muted-foreground">{selected.theme}</p>
            )}
          </div>
        </div>

        <Tabs
          value={detailTab}
          onValueChange={(next) => setDetailTab(next as "overview" | "leaderboard")}
          className="gap-4"
        >
          <TabsList variant="line" aria-label="War view" className="h-9 gap-4 border-b border-border/40 p-0">
            <TabsTrigger
              value="overview"
              className="flex-none rounded-none px-1 pb-2 text-xs font-semibold after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground"
            >
              {selected.kind === "ongoing" ? "Match & Entries" : "Match Results"}
            </TabsTrigger>
            <TabsTrigger
              value="leaderboard"
              className="flex-none rounded-none px-1 pb-2 text-xs font-semibold after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground"
            >
              Leaderboard
            </TabsTrigger>
          </TabsList>

          <TabsContent value="overview" className="flex flex-col gap-5">
            {selected.kind === "ongoing" ? (
              <>
                <WarStatusCard
                  war={war}
                  view={view}
                  clan={clanBannerInfo}
                  countdown={
                    <WarCountdown
                      label={PHASE_LABELS[view.phase]}
                      at={nextChangeAt(front.data)}
                      timeLeft={timeLeft}
                    />
                  }
                  actions={
                    <>
                      {view.canRegister && (
                        <Button
                          type="button"
                          disabled={register.isPending}
                          onClick={() =>
                            void runClanAction(
                              () => register.mutateAsync(),
                              "Your clan is registered",
                              WAR_ERROR_OVERRIDES,
                            )
                          }
                        >
                          {register.isPending ? "Registering…" : "Register your clan"}
                        </Button>
                      )}
                      {view.canWithdraw && (
                        <Button type="button" variant="outline" onClick={askToWithdraw}>
                          Withdraw
                        </Button>
                      )}
                      {view.linksToVoting && (
                        <Button nativeButton={false} render={<Link href="/wars" />}>
                          Vote on other matches
                        </Button>
                      )}
                    </>
                  }
                />
                {view.showsEntries && (
                  <WarEntriesContainer
                    flat
                    canSubmit={view.canSubmit}
                    canSetLineup={view.canSetLineup}
                  />
                )}
              </>
            ) : (
              <PastWarDetail slug={slug} warId={selected.warId} />
            )}
          </TabsContent>

          <TabsContent value="leaderboard">
            <SeasonStandings season={selected.season} />
          </TabsContent>
        </Tabs>

        <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
      </div>
    );
  }

  // Borderless Apple TV-style list of Ongoing + Past wars
  const showOngoing = hasOngoing && (filter === "all" || filter === "ongoing");
  const showPast = filter === "all" || filter === "past";
  const hasVisiblePast = showPast && pastItems.length > 0;
  const isEmptyList = !showOngoing && !hasVisiblePast;

  return (
    <section aria-labelledby="clan-wars-heading" className="mx-auto flex w-full max-w-3xl min-w-0 flex-col gap-3 pt-1">
      <div className="flex items-baseline justify-between gap-2">
        <h2
          id="clan-wars-heading"
          className="font-heading text-xl font-black tracking-tight text-foreground"
        >
          Wars
        </h2>
        {season && (
          <span className="text-xs font-medium text-muted-foreground tabular-nums">
            #{season.rank} · {season.vp} VP · {season.wins}W {season.draws}D {season.losses}L
          </span>
        )}
      </div>

      <Tabs
        value={filter}
        onValueChange={(next) => setFilter(next as WarFilter)}
        className="border-b border-border/50"
      >
        <TabsList variant="line" aria-label="Filter wars" className="h-9 gap-4 p-0">
          <TabsTrigger
            value="all"
            className="flex-none rounded-none px-1 pb-2 text-xs font-semibold after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground"
          >
            All
          </TabsTrigger>
          <TabsTrigger
            value="ongoing"
            className="flex-none rounded-none px-1 pb-2 text-xs font-semibold after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground"
          >
            Ongoing ({hasOngoing ? 1 : 0})
          </TabsTrigger>
          <TabsTrigger
            value="past"
            className="flex-none rounded-none px-1 pb-2 text-xs font-semibold after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground"
          >
            Past ({pastItems.length})
          </TabsTrigger>
        </TabsList>
      </Tabs>

      {isEmptyList ? (
        <p className="py-10 text-center text-sm text-muted-foreground">
          {filter === "ongoing"
            ? "No war running right now."
            : filter === "past"
              ? "This clan hasn't finished a war yet."
              : "No wars to show yet."}
        </p>
      ) : (
        <div className="divide-y divide-border/40">
          {showOngoing && war && (
            <WarMatchRow
              clan={clanBannerInfo}
              opponent={view.opponent}
              statusLabel={PHASE_LABELS[view.phase]}
              meta={`S${war.season} · W${war.number} · ${war.theme.title}`}
              onOpen={() =>
                openWar({
                  kind: "ongoing",
                  season: war.season,
                  label: `Season ${war.season}, War ${war.number}`,
                })
              }
            />
          )}
          {hasVisiblePast &&
            pastItems.map((item) => {
              const score =
                item.outcome === "bye"
                  ? OUTCOME_LABELS[item.outcome]
                  : `${item.duels_won}–${item.duels_lost} · ${OUTCOME_LABELS[item.outcome]}`;
              return (
                <WarMatchRow
                  key={item.war_id}
                  clan={clanBannerInfo}
                  opponent={item.opponent}
                  statusLabel="Final"
                  meta={`${score} · ${localTime(item.results_at)}`}
                  isFinal
                  onOpen={() =>
                    openWar({
                      kind: "past",
                      warId: item.war_id,
                      season: item.season,
                      label: `Season ${item.season}, War ${item.number}`,
                      theme: item.theme,
                    })
                  }
                />
              );
            })}
        </div>
      )}

      {showPast && history.hasNextPage && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="mt-2 self-center"
          disabled={history.isFetchingNextPage}
          onClick={() => void history.fetchNextPage()}
        >
          {history.isFetchingNextPage ? "Loading…" : "Load more"}
        </Button>
      )}
    </section>
  );
}
