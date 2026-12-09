import { describe, expect, it } from "vitest";
import { PostPoll } from "./feed-types";
import { applyPollVoteResult, pollOptionViews } from "./poll";

const poll: PostPoll = {
  duration: "1 day",
  totalVotes: 4,
  options: [
    { id: "1", text: "Gojo", votes: 3 },
    { id: "2", text: "Sukuna", votes: 1 },
  ],
};

describe("pollOptionViews", () => {
  it("uses server totals as-is for a returning voter (no extra +1)", () => {
    const views = pollOptionViews(poll, "1");
    expect(views.map((v) => v.percent)).toEqual([75, 25]);
    expect(views.map((v) => v.votes)).toEqual([3, 1]);
    expect(views[0].isSelected).toBe(true);
  });

  it("returns 0% when nobody has voted", () => {
    const empty = { ...poll, totalVotes: 0, options: poll.options.map((o) => ({ ...o, votes: 0 })) };
    expect(pollOptionViews(empty, null).map((v) => v.percent)).toEqual([0, 0]);
  });
});

describe("applyPollVoteResult", () => {
  it("takes counts and total from the vote response", () => {
    const next = applyPollVoteResult(poll, {
      option_id: 2,
      total_votes: 5,
      options: [
        { id: 1, votes_count: 3 },
        { id: 2, votes_count: 2 },
      ],
    });
    expect(next.totalVotes).toBe(5);
    expect(next.options.map((o) => o.votes)).toEqual([3, 2]);
    expect(next.options.map((o) => o.text)).toEqual(["Gojo", "Sukuna"]);
  });
});
