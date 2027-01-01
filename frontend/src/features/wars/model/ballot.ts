import type { BallotSide, WarFront } from "./war";

/** The API takes at most this many ids to leave out. */
const MAX_HIDDEN = 50;

/** Where a voter is. Each turn asks for one duel, without those they have been through. */
export interface BallotTurn {
  /** Goes up when every duel was seen once, so that the skipped ones come back. */
  round: number;
  /** Duels voted on or skipped in this round, oldest first. */
  hidden: string[];
  /** Votes cast since the page opened. */
  votes: number;
}

export const FIRST_TURN: BallotTurn = { round: 0, hidden: [], votes: 0 };

/** The turn after a duel. Voting and skipping lead to the same one, so it can be loaded early. */
export function turnAfter(turn: BallotTurn, duelId: string, hasVoted: boolean): BallotTurn {
  return {
    ...turn,
    hidden: [...turn.hidden, duelId].slice(-MAX_HIDDEN),
    votes: turn.votes + (hasVoted ? 1 : 0),
  };
}

/** Starts again with everything still open, which is what was skipped and anything new. */
export function nextRound(turn: BallotTurn): BallotTurn {
  return { ...turn, round: turn.round + 1, hidden: [] };
}

/** A round is over when nothing is left that wasn't hidden. */
export const isRoundOver = (turn: BallotTurn, duel: unknown): boolean =>
  !duel && turn.hidden.length > 0;

/** An answer may have been asked for before the last vote, which it then still counts. */
export function duelsLeft(remaining: number, votesBefore: number, votesNow: number): number {
  return Math.max(1, remaining - (votesNow - votesBefore));
}

interface PressedKey {
  key: string;
  repeat: boolean;
  altKey: boolean;
  ctrlKey: boolean;
  metaKey: boolean;
  shiftKey: boolean;
}

/** The side an arrow key points at. Enter needs nothing: it presses the focused button. */
export function sideOfKey(event: PressedKey): BallotSide | null {
  if (event.repeat || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return null;
  if (event.key === "ArrowLeft") return "left";
  return event.key === "ArrowRight" ? "right" : null;
}

/** The refusals after which this duel can't be voted on again, so the page moves on. */
export type VoteRefusal = "next" | "restart" | "stay";

export function afterRefusal(code: string | null): VoteRefusal {
  switch (code) {
    case "already_voted":
    case "duel_not_found":
    case "cannot_vote":
      return "next";
    case "voting_closed":
    case "no_current_war":
      return "restart";
    default:
      return "stay";
  }
}

/** When voting opens next, or null without a war to take the length of its phases from. */
export function nextVotingAt({ war, schedule }: WarFront): number | null {
  if (!war) return null;
  const opens = Date.parse(war.submissions_close_at);
  if (war.status === "registration" || war.status === "submission") return opens;
  return Date.parse(schedule.next_opens_at) + opens - Date.parse(war.starts_at);
}
