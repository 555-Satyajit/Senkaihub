import { PostPoll } from "./feed-types";

export interface PollVoteResult {
  option_id: number;
  total_votes: number;
  options: { id: number; votes_count: number }[];
}

export interface PollOptionView {
  id: string;
  text: string;
  votes: number;
  percent: number;
  isSelected: boolean;
}

/**
 * Percentages from server counts only. The server totals already include the viewer's own
 * vote, so nothing is added on the client (that double-counted returning voters).
 */
export function pollOptionViews(poll: PostPoll, selectedOptionId: string | null): PollOptionView[] {
  return poll.options.map((o) => ({
    id: o.id,
    text: o.text,
    votes: o.votes,
    percent: poll.totalVotes > 0 ? Math.round((o.votes / poll.totalVotes) * 100) : 0,
    isSelected: o.id === selectedOptionId,
  }));
}

/** Replaces counts with the authoritative ones returned by `POST /posts/{id}/vote`. */
export function applyPollVoteResult(poll: PostPoll, result: PollVoteResult): PostPoll {
  const counts = new Map(result.options.map((o) => [String(o.id), o.votes_count]));
  return {
    ...poll,
    options: poll.options.map((o) => ({ ...o, votes: counts.get(o.id) ?? o.votes })),
    totalVotes: result.total_votes,
  };
}
