"use client";

import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "@/components/ui/toast";
import { clanErrorCode, retryClanQuery } from "@/features/clans";
import { castVote, fetchBallot } from "../api/wars-api";
import {
  afterRefusal,
  duelsLeft,
  FIRST_TURN,
  isRoundOver,
  nextRound,
  turnAfter,
  type BallotTurn,
} from "../model/ballot";
import type { BallotSide } from "../model/war";
import { warErrorMessage } from "../model/war-errors";
import { warKeys } from "./war-keys";

/** An answer is kept as it is: a new one would swap the drawings while somebody is choosing. */
const turnQuery = (username: string, { round, hidden, votes }: BallotTurn) => ({
  queryKey: warKeys.ballot(username, round, hidden),
  queryFn: async () => ({ ...(await fetchBallot(hidden)), votesBefore: votes }),
  staleTime: Infinity,
  gcTime: 0, // Coming back to the page must not show a duel that was voted on meanwhile.
  retry: retryClanQuery,
});

/** The duel to judge, the one after it, and what the voter can do. */
export function useBallot(username: string) {
  const queryClient = useQueryClient();
  const [turn, setTurn] = useState(FIRST_TURN);
  const isSending = useRef(false);

  const current = useQuery(turnQuery(username, turn));
  const duel = current.data?.duel ?? null;
  const isOver = current.isSuccess && isRoundOver(turn, duel);
  // The answer for the last turn of a round may be older than the last vote, so it is asked again.
  if (isOver) setTurn(nextRound(turn));

  const next = useQuery({
    ...turnQuery(username, duel ? turnAfter(turn, duel.id, false) : turn),
    enabled: duel !== null,
  });

  const mutation = useMutation({
    mutationFn: ({ id, side }: { id: string; side: BallotSide }) => castVote(id, side),
  });

  async function vote(side: BallotSide) {
    if (!duel || isSending.current) return;
    isSending.current = true;
    try {
      await mutation.mutateAsync({ id: duel.id, side });
      setTurn(turnAfter(turn, duel.id, true));
    } catch (error) {
      toast.add({ type: "error", title: warErrorMessage(error) });
      const then = afterRefusal(clanErrorCode(error));
      if (then === "next") setTurn(turnAfter(turn, duel.id, false));
      if (then === "restart") {
        setTurn(nextRound(turn));
        void queryClient.invalidateQueries({ queryKey: warKeys.all });
      }
    } finally {
      isSending.current = false;
    }
  }

  return {
    duel,
    nextDuel: next.data?.duel ?? null,
    left: current.data ? duelsLeft(current.data.remaining, current.data.votesBefore, turn.votes) : 0,
    isLoading: current.isPending || isOver,
    error: current.error,
    retry: () => void current.refetch(),
    isVoting: mutation.isPending,
    vote: (side: BallotSide) => void vote(side),
    skip: () => {
      if (duel && !isSending.current) setTurn(turnAfter(turn, duel.id, false));
    },
  };
}
