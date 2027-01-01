"use client";

import { useSearchParams } from "next/navigation";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { parseWarTab, warTabHref, type WarTab } from "../model/leaderboard";
import { LatestResultsContainer } from "./LatestResultsContainer";
import { LeaderboardContainer } from "./LeaderboardContainer";
import { VoteContainer } from "./VoteContainer";

/** The page about all clans' wars: voting, and the standings with the latest results. */
export function WarsPageContainer() {
  const tab = parseWarTab(useSearchParams().get("tab"));
  return (
    <div className="mx-auto flex w-full max-w-5xl min-w-0 flex-col gap-5">
      <h1 className="font-heading text-2xl font-black tracking-tight text-foreground sm:text-3xl">
        Clan wars
      </h1>
      <Tabs
        value={tab}
        // Next.js keeps useSearchParams in step with it, without asking the server again.
        onValueChange={(next) =>
          window.history.replaceState(null, "", warTabHref(next as WarTab))
        }
        className="gap-5"
      >
        <TabsList aria-label="Clan wars" className="group-data-horizontal/tabs:h-10">
          <TabsTrigger value="vote" className="px-4 font-bold">
            Vote
          </TabsTrigger>
          <TabsTrigger value="leaderboard" className="px-4 font-bold">
            Leaderboard
          </TabsTrigger>
        </TabsList>
        <TabsContent value="vote">
          <VoteContainer />
        </TabsContent>
        <TabsContent value="leaderboard" className="flex min-w-0 flex-col gap-5">
          <LeaderboardContainer />
          <LatestResultsContainer />
        </TabsContent>
      </Tabs>
    </div>
  );
}
