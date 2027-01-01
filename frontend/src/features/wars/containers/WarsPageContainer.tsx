"use client";

import { useSearchParams } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useWarFront } from "../hooks/use-war-front";
import { parseWarTab, warTabHref, type WarTab } from "../model/leaderboard";
import { PHASE_LABELS, warPhase } from "../model/war-view";
import { LatestResultsContainer } from "./LatestResultsContainer";
import { LeaderboardContainer } from "./LeaderboardContainer";
import { VoteContainer } from "./VoteContainer";

const TAB_TRIGGER_CLASS =
  "flex-none rounded-none px-1 pb-2.5 text-sm font-semibold text-muted-foreground after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground";

/** The page about all clans' wars: voting, and the standings with the latest results. */
export function WarsPageContainer() {
  const tab = parseWarTab(useSearchParams().get("tab"));
  const front = useWarFront();
  const war = front.data?.war ?? null;
  const phase = warPhase(war);

  return (
    <div className="mx-auto flex w-full max-w-4xl min-w-0 flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h1 className="font-heading text-2xl font-black tracking-tight text-foreground sm:text-3xl">
            Clan wars
          </h1>
          {war && (
            <p className="mt-0.5 text-xs font-medium text-muted-foreground sm:text-sm">
              Season {war.season} · War {war.number} · {war.theme.title}
            </p>
          )}
        </div>
        {war && phase !== "none" && (
          <Badge
            style={{ background: "var(--gradient-btn)" }}
            className="h-6 rounded-[6px] border-0 px-2.5 text-[11px] font-bold tracking-wide text-primary-foreground uppercase"
          >
            {PHASE_LABELS[phase]}
          </Badge>
        )}
      </div>

      <Tabs
        value={tab}
        // Next.js keeps useSearchParams in step with it, without asking the server again.
        onValueChange={(next) =>
          window.history.replaceState(null, "", warTabHref(next as WarTab))
        }
        className="gap-6"
      >
        <div className="border-b border-border/50">
          <TabsList variant="line" aria-label="Clan wars" className="h-10 gap-5 p-0">
            <TabsTrigger value="vote" className={TAB_TRIGGER_CLASS}>
              Vote
            </TabsTrigger>
            <TabsTrigger value="leaderboard" className={TAB_TRIGGER_CLASS}>
              Leaderboard
            </TabsTrigger>
          </TabsList>
        </div>

        <TabsContent value="vote">
          <VoteContainer />
        </TabsContent>
        <TabsContent value="leaderboard" className="flex min-w-0 flex-col gap-8">
          <LeaderboardContainer />
          <LatestResultsContainer />
        </TabsContent>
      </Tabs>
    </div>
  );
}
