import { describe, expect, it } from "vitest";
import { entry, match, resultEntry, resultMatch, viewer, war } from "./test-data";
import { isSameLineup, lineupHint, moveEntry, presentOnly, savedLineup, toggleEntry } from "./lineup";
import { countdownText, localTime, nextChangeAt, pollDelay, serverTime } from "./war-clock";
import { lastMatchOf, matchOutcomeText, matchView, warFrontView, warPhase } from "./war-view";

const front = (current: ReturnType<typeof war> | null, slug = "alpha") =>
  warFrontView(current, slug, "Alpha");

describe("what each status shows", () => {
  it("has nothing but the next opening without a war, or with a cancelled one", () => {
    expect(warPhase(null)).toBe("none");
    expect(front(null)).toMatchObject({ phase: "none", canRegister: false, showsEntries: false });
    const cancelled = front(war({ status: "cancelled", matches: [match], viewer: viewer() }));
    expect(cancelled).toMatchObject({ phase: "none", opponent: null, canSubmit: false });
    expect(cancelled.text).toContain("cancelled");
  });

  it("shows a member whether the clan is registered, and a co-leader the buttons", () => {
    expect(front(war({ viewer: viewer() }))).toMatchObject({
      text: "Your clan isn't registered yet. Its leader or a co-leader can register it.",
      canRegister: false,
      canWithdraw: false,
    });
    expect(front(war({ viewer: viewer({ registered: true }) })).text).toContain("is registered");
    const coLeader = { can_manage: true };
    expect(front(war({ viewer: viewer({ ...coLeader, can_register: true }) }))).toMatchObject({
      canRegister: true,
      canWithdraw: false,
    });
    expect(
      front(war({ viewer: viewer({ ...coLeader, registered: true, can_withdraw: true }) })),
    ).toMatchObject({ canRegister: false, canWithdraw: true });
    expect(front(war({ viewer: viewer(coLeader) })).text).toContain("needs more members");
  });

  it("shows a member their own entry while entries are open, and a co-leader the lineup", () => {
    const submission = { status: "submission" as const, matches: [match] };
    const member = front(war({ ...submission, viewer: viewer({ can_submit: true }) }));
    expect(member).toMatchObject({ showsEntries: true, canSubmit: true, canSetLineup: false });
    expect(member.opponent?.slug).toBe("beta");
    const coLeader = front(war({ ...submission, viewer: viewer({ can_set_lineup: true }) }));
    expect(coLeader).toMatchObject({ showsEntries: true, canSetLineup: true });
  });

  it("links to the voting page while voting is open, and hides the entries", () => {
    const view = front(war({ status: "voting", matches: [match], viewer: viewer() }));
    expect(view).toMatchObject({ phase: "voting", linksToVoting: true, showsEntries: false });
  });

  it("waits for the results during the review", () => {
    const view = front(war({ status: "review", matches: [match], viewer: viewer() }));
    expect(view).toMatchObject({ phase: "review", linksToVoting: false });
    expect(view.text).toContain("on Monday");
  });

  it("gives outsiders the match without any control", () => {
    for (const visitor of [null, viewer({ clan_slug: "gamma", can_manage: true, can_register: true })]) {
      const view = front(war({ status: "submission", matches: [match], viewer: visitor }), "beta");
      expect(view.opponent?.slug).toBe("alpha");
      expect(view).toMatchObject({
        canRegister: false,
        canSubmit: false,
        canSetLineup: false,
        showsEntries: false,
      });
    }
  });

  it("explains a bye and a clan that stayed out", () => {
    const bye = { ...match, clan_b: null, is_bye: true };
    const view = front(war({ status: "submission", matches: [bye], viewer: viewer() }));
    expect(view).toMatchObject({ showsEntries: false, opponent: null });
    expect(view.text).toContain("no opponent");
    expect(front(war({ status: "voting", viewer: viewer() })).text).toBe(
      "Your clan isn't in this war.",
    );
  });
});

describe("results", () => {
  const duels = [
    { slot: 1, entry_a: resultEntry(7), entry_b: resultEntry(4), result: "a", is_walkover: false },
    { slot: 2, entry_a: resultEntry(0), entry_b: null, result: "a", is_walkover: true },
    { slot: 3, entry_a: resultEntry(5), entry_b: resultEntry(5), result: "draw", is_walkover: false },
  ] as const;

  it("puts the page's own clan first", () => {
    const own = matchView(resultMatch({ duels: [...duels] }), "beta");
    expect([own.left?.slug, own.right?.slug]).toEqual(["beta", "alpha"]);
    expect(own).toMatchObject({ winner: "right", score: [0, 2] });
    expect(own.duels[0]).toMatchObject({ left: { votes: 4 }, right: { votes: 7 }, winner: "right" });
    expect(own.duels[1]).toMatchObject({ left: null, isWalkover: true });
    expect(own.duels[2].winner).toBeNull();
    expect(matchView(resultMatch({ duels: [...duels] }), "alpha").score).toEqual([2, 0]);
  });

  it("names the winner, and copes with clans that are gone", () => {
    expect(matchOutcomeText(matchView(resultMatch()))).toBe("Alpha won");
    expect(matchOutcomeText(matchView(resultMatch({ result: "draw" })))).toBe("A draw");
    expect(matchOutcomeText(matchView(resultMatch({ clan_a: null })))).toBe("A clan that is gone won");
    const bye = resultMatch({ clan_b: null, is_bye: true, result: "bye" });
    expect(matchOutcomeText(matchView(bye))).toBe("Alpha had no opponent");
  });

  it("finds the clan's match, or nothing when it stayed out", () => {
    const results = {
      war_id: 1, season: 1, number: 1, results_at: "", theme: { title: "", description: "" },
      matches: [resultMatch()],
    };
    expect(lastMatchOf(results, "beta")?.id).toBe(5);
    expect(lastMatchOf(results, "gamma")).toBeNull();
  });
});

describe("the clock", () => {
  const schedule = {
    server_time: "2027-01-04T12:00:00Z",
    next_opens_at: "2027-01-11T00:00:00Z",
    last_results_war_id: null,
  };

  it("counts down in the two largest units", () => {
    const [minute, hour, day] = [60_000, 3_600_000, 86_400_000];
    expect(countdownText(2 * day + 4 * hour + 9 * minute)).toBe("2 days 4 hours");
    expect(countdownText(day)).toBe("1 day");
    expect(countdownText(hour + minute)).toBe("1 hour 1 minute");
    expect(countdownText(61_000)).toBe("1 minute 1 second");
    expect(countdownText(200)).toBe("1 second");
    expect(countdownText(-5)).toBe("0 seconds");
  });

  it("goes by the server's time however wrong the visitor's clock is", () => {
    const wrong = Date.parse("2031-06-01T00:00:00Z");
    expect(serverTime(schedule.server_time, wrong, wrong + 5_000)).toBe(
      Date.parse("2027-01-04T12:00:05Z"),
    );
  });

  it("knows what ends each status", () => {
    const ends = (status: Parameters<typeof war>[0]) =>
      new Date(nextChangeAt({ war: war(status), schedule })).toISOString().slice(0, 10);
    expect(ends({ status: "registration" })).toBe("2027-01-05");
    expect(ends({ status: "submission" })).toBe("2027-01-08");
    expect(ends({ status: "voting" })).toBe("2027-01-10");
    expect(ends({ status: "review" })).toBe("2027-01-11");
    expect(ends({ status: "cancelled" })).toBe("2027-01-11");
  });

  it("asks when the phase ends, then every 30 seconds until the server has moved on", () => {
    const ending = { war: war({ registration_closes_at: "2027-01-04T12:01:00Z" }), schedule };
    expect(pollDelay(ending, 0, 0)).toBe(61_000);
    expect(pollDelay(ending, 0, 60_000)).toBe(30_000);
    expect(pollDelay(ending, 0, 600_000)).toBe(30_000);
    expect(pollDelay({ war: war(), schedule }, 0, 0)).toBe(300_000);
  });

  it("shows a moment in the viewer's own time", () => {
    const text = localTime("2027-01-11T00:00:00Z", "Asia/Kolkata");
    expect(text).toMatch(/Mon, Jan 11, 5:30\sAM/);
  });
});

describe("the lineup", () => {
  it("starts from the saved slots", () => {
    expect(savedLineup([entry(1), entry(2, 2), entry(3, 1)])).toEqual([3, 2]);
  });

  it("takes three at most, and lets go of each", () => {
    expect(toggleEntry([1, 2], 3)).toEqual([1, 2, 3]);
    expect(toggleEntry([1, 2, 3], 4)).toEqual([1, 2, 3]);
    expect(toggleEntry([1, 2, 3], 2)).toEqual([1, 3]);
  });

  it("moves one place, and not past the ends", () => {
    expect(moveEntry([1, 2, 3], 3, -1)).toEqual([1, 3, 2]);
    expect(moveEntry([1, 2, 3], 1, 1)).toEqual([2, 1, 3]);
    expect(moveEntry([1, 2, 3], 1, -1)).toEqual([1, 2, 3]);
    expect(moveEntry([1, 2, 3], 3, 1)).toEqual([1, 2, 3]);
    expect(moveEntry([1], 9, 1)).toEqual([1]);
  });

  it("forgets withdrawn drawings and notices changes", () => {
    expect(presentOnly([1, 2], [entry(2)])).toEqual([2]);
    expect(isSameLineup([1, 2], [1, 2])).toBe(true);
    expect(isSameLineup([1, 2], [2, 1])).toBe(false);
  });

  it("says what happens to free places", () => {
    expect(lineupHint([1, 2, 3], 5)).toContain("All three");
    expect(lineupHint([1], 4)).toContain("earliest");
    expect(lineupHint([1], 2)).toContain("loses");
  });
});
