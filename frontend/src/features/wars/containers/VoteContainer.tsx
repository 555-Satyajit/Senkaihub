"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";
import { loginPath, useCurrentUser } from "@/features/auth";
import { ClanListSkeleton, ClanMessage } from "@/features/clans";
import { WarCountdown } from "../components/WarCountdown";
import { useTimeLeft, useWarFront } from "../hooks/use-war-front";
import { nextVotingAt } from "../model/ballot";
import { localTime, nextChangeAt } from "../model/war-clock";
import { warErrorMessage } from "../model/war-errors";
import { COUNTDOWN_LABELS, warPhase } from "../model/war-view";
import { BallotContainer } from "./BallotContainer";

/** The Vote tab: a duel to judge, or why there is none right now. */
export function VoteContainer() {
  const viewer = useCurrentUser();
  const front = useWarFront();
  const timeLeft = useTimeLeft(front);

  if (front.isPending) return <ClanListSkeleton label="Loading the vote" />;
  if (!front.data) {
    return (
      <ClanMessage
        title="We couldn't load the vote"
        text={warErrorMessage(front.error)}
        onRetry={() => void front.refetch()}
      />
    );
  }

  const phase = warPhase(front.data.war);
  const countdown = (
    <WarCountdown label={COUNTDOWN_LABELS[phase]} at={nextChangeAt(front.data)} timeLeft={timeLeft} />
  );
  if (phase !== "voting") {
    const opens = nextVotingAt(front.data);
    return (
      <section className="flex flex-col items-start gap-3 border-t border-border/40 py-8">
        <div className="space-y-1">
          <h2 className="font-heading text-lg font-bold text-foreground">Voting is closed</h2>
          <p className="max-w-prose text-sm text-muted-foreground">
            {opens === null
              ? "Voting opens in the next clan war, once its drawings are in."
              : `Voting opens next on ${localTime(opens)}.`}
          </p>
        </div>
        {countdown}
      </section>
    );
  }
  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-border/40 pb-4">
        <p className="max-w-prose text-sm text-muted-foreground">
          Choose the drawing you like more. Artists, clans, and vote counts stay hidden until
          results are published.
        </p>
        <div className="shrink-0">{countdown}</div>
      </div>
      {viewer.user ? (
        <BallotContainer key={viewer.user.username} username={viewer.user.username} />
      ) : (
        <ClanMessage
          title="Sign in to vote"
          text="Anyone outside the two clans can judge their drawings."
          action={
            <Button nativeButton={false} render={<Link href={loginPath("/wars")} />}>
              Sign in
            </Button>
          }
        />
      )}
    </div>
  );
}
