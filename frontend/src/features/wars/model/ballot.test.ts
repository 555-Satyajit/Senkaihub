import { describe, expect, it } from "vitest";
import {
  afterRefusal,
  duelsLeft,
  FIRST_TURN,
  isRoundOver,
  nextRound,
  nextVotingAt,
  sideOfKey,
  turnAfter,
} from "./ballot";
import { war } from "./test-data";

describe("skip order", () => {
  it("leads to the same duel after a vote and after a skip", () => {
    const voted = turnAfter(FIRST_TURN, "a", true);
    const skipped = turnAfter(FIRST_TURN, "a", false);
    expect(voted.hidden).toEqual(skipped.hidden);
    expect([voted.votes, skipped.votes]).toEqual([1, 0]);
  });

  it("brings skipped duels back once everything else was seen", () => {
    const turn = turnAfter(turnAfter(FIRST_TURN, "a", false), "b", true);
    expect(isRoundOver(turn, { id: "c" })).toBe(false);
    expect(isRoundOver(turn, null)).toBe(true);
    expect(nextRound(turn)).toEqual({ round: 1, hidden: [], votes: 1 });
  });

  it("is done when a fresh round has nothing", () => {
    expect(isRoundOver(nextRound(FIRST_TURN), null)).toBe(false);
  });

  it("forgets the oldest when the API would refuse a longer list", () => {
    let turn = FIRST_TURN;
    for (let id = 0; id <= 50; id += 1) turn = turnAfter(turn, `${id}`, false);
    expect(turn.hidden).toHaveLength(50);
    expect(turn.hidden[0]).toBe("1");
  });
});

describe("duelsLeft", () => {
  it("leaves out votes cast since the answer was asked for", () => {
    expect(duelsLeft(7, 2, 3)).toBe(6);
    expect(duelsLeft(7, 3, 3)).toBe(7);
  });

  it("never says none while a duel is showing", () => {
    expect(duelsLeft(1, 0, 1)).toBe(1);
  });
});

describe("sideOfKey", () => {
  const press = (key: string, more = {}) =>
    sideOfKey({
      key,
      repeat: false,
      altKey: false,
      ctrlKey: false,
      metaKey: false,
      shiftKey: false,
      ...more,
    });

  it("turns the arrows into sides", () => {
    expect(press("ArrowLeft")).toBe("left");
    expect(press("ArrowRight")).toBe("right");
  });

  it("leaves every other key alone", () => {
    for (const key of ["Enter", " ", "ArrowUp", "ArrowDown", "a"]) expect(press(key)).toBeNull();
  });

  it("ignores a held key and the browser's own shortcuts", () => {
    expect(press("ArrowLeft", { repeat: true })).toBeNull();
    for (const key of ["altKey", "ctrlKey", "metaKey", "shiftKey"]) {
      expect(press("ArrowLeft", { [key]: true })).toBeNull();
    }
  });
});

describe("afterRefusal", () => {
  it("moves on when this duel can't be voted on again", () => {
    expect(afterRefusal("already_voted")).toBe("next");
    expect(afterRefusal("duel_not_found")).toBe("next");
    expect(afterRefusal("voting_closed")).toBe("restart");
  });

  it("stays when trying again could work", () => {
    expect(afterRefusal(null)).toBe("stay");
    expect(afterRefusal("rate_limited")).toBe("stay");
  });
});

describe("nextVotingAt", () => {
  const schedule = {
    server_time: "2027-01-04T12:00:00Z",
    next_opens_at: "2027-01-11T00:00:00Z",
    last_results_war_id: null,
  };

  it("is when this war's entries close", () => {
    for (const status of ["registration", "submission"] as const) {
      expect(nextVotingAt({ war: war({ status }), schedule })).toBe(
        Date.parse("2027-01-08T00:00:00Z"),
      );
    }
  });

  it("is in the next war once this one's voting is over", () => {
    expect(nextVotingAt({ war: war({ status: "review" }), schedule })).toBe(
      Date.parse("2027-01-15T00:00:00Z"),
    );
  });

  it("is unknown without a war", () => {
    expect(nextVotingAt({ war: null, schedule })).toBeNull();
  });
});
