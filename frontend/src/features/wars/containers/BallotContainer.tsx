"use client";

import { useState } from "react";
import { ClanListSkeleton, ClanMessage, clanErrorCode } from "@/features/clans";
import { BallotDuel } from "../components/BallotDuel";
import { DuelPreload } from "../components/DuelPreload";
import { useBallot } from "../hooks/use-ballot";
import { warErrorMessage } from "../model/war-errors";
import type { BallotSide } from "../model/war";

/** Judging duels, one after another, while voting is open. */
export function BallotContainer({ username }: { username: string }) {
  const ballot = useBallot(username);
  // Only a duel that replaces another takes the focus, not the first one on the page.
  const [hasActed, setHasActed] = useState(false);
  const act = (action: () => void) => {
    setHasActed(true);
    action();
  };

  if (ballot.isLoading) return <ClanListSkeleton label="Loading the next duel" />;
  if (ballot.error) {
    const code = clanErrorCode(ballot.error);
    if (code === "cannot_vote" || code === "onboarding_required") {
      return <ClanMessage title="You can't vote yet" text={warErrorMessage(ballot.error)} />;
    }
    return (
      <ClanMessage
        title={code === "voting_closed" ? "Voting just closed" : "We couldn't load the next duel"}
        text={warErrorMessage(ballot.error)}
        onRetry={ballot.retry}
      />
    );
  }
  if (!ballot.duel) {
    return (
      <ClanMessage
        title="Nothing left to vote on"
        text="You've judged every duel you can. The results come out when the war ends."
      />
    );
  }
  return (
    <>
      <BallotDuel
        key={ballot.duel.id}
        duel={ballot.duel}
        left={ballot.left}
        takesFocus={hasActed}
        isVoting={ballot.isVoting}
        onVote={(side: BallotSide) => act(() => ballot.vote(side))}
        onSkip={() => act(ballot.skip)}
      />
      {ballot.nextDuel && <DuelPreload key={ballot.nextDuel.id} duel={ballot.nextDuel} />}
    </>
  );
}
