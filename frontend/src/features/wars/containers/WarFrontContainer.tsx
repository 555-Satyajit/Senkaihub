"use client";

import { useState } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import {
  ClanConfirmDialog,
  ClanListSkeleton,
  ClanMessage,
  runClanAction,
  useClan,
  type ClanConfirmation,
} from "@/features/clans";
import { WarCountdown } from "../components/WarCountdown";
import { WarStatusCard } from "../components/WarStatusCard";
import { useTimeLeft, useWarFront } from "../hooks/use-war-front";
import { useRegisterClan, useWithdrawClan } from "../hooks/use-wars";
import { nextChangeAt } from "../model/war-clock";
import { WAR_ERROR_OVERRIDES, warErrorMessage } from "../model/war-errors";
import { COUNTDOWN_LABELS, warFrontView } from "../model/war-view";
import { ClanResultContainer } from "./ClanResultContainer";
import { WarEntriesContainer } from "./WarEntriesContainer";
import { WarHistoryContainer } from "./WarHistoryContainer";

/** A clan page's Wars tab: this week's war, the last results and the clan's history. */
export function WarFrontContainer({ slug }: { slug: string }) {
  const clanName = useClan(slug).data?.name ?? "This clan";
  const front = useWarFront();
  const timeLeft = useTimeLeft(front);
  const register = useRegisterClan();
  const withdraw = useWithdrawClan();
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);

  if (front.isPending) return <ClanListSkeleton label="Loading the clan war" />;
  if (!front.data) {
    return (
      <ClanMessage
        title="We couldn't load the clan war"
        text={warErrorMessage(front.error)}
        onRetry={() => void front.refetch()}
      />
    );
  }

  const { war, schedule } = front.data;
  const view = warFrontView(war, slug, clanName);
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

  return (
    <div className="flex min-w-0 flex-col gap-5">
      <WarStatusCard
        war={war}
        view={view}
        countdown={
          <WarCountdown
            label={COUNTDOWN_LABELS[view.phase]}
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
            <Button
              variant={view.linksToVoting ? "default" : "outline"}
              nativeButton={false}
              render={<Link href={view.linksToVoting ? "/wars" : "/wars?tab=leaderboard"} />}
            >
              {view.linksToVoting ? "Vote on other matches" : "Leaderboard"}
            </Button>
          </>
        }
      />
      {view.showsEntries && (
        <WarEntriesContainer canSubmit={view.canSubmit} canSetLineup={view.canSetLineup} />
      )}
      {schedule.last_results_war_id !== null && (
        <ClanResultContainer slug={slug} warId={schedule.last_results_war_id} />
      )}
      <WarHistoryContainer slug={slug} />
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </div>
  );
}
