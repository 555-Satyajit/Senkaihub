import { describe, expect, it } from "vitest";
import {
  isNewlyUnlocked,
  lockedGroupLabel,
  needsUnlockConfirmation,
  postInVaultHref,
  progressLabel,
  progressSavedText,
  unlockCount,
  unlockQuestion,
  vaultHref,
} from "./vault-view";

const locked = [
  { unlock_unit: 8, count: 2 },
  { unlock_unit: 12, count: 4 },
  { unlock_unit: 20, count: 1 },
];

describe("unit labels", () => {
  it("speaks of episodes for anime and chapters for manga", () => {
    expect(lockedGroupLabel("anime", { unlock_unit: 12, count: 4 })).toBe("Episode 12: 4 posts");
    expect(lockedGroupLabel("manga", { unlock_unit: 3, count: 1 })).toBe("Chapter 3: 1 post");
    expect(progressLabel("anime", 5, 12)).toBe("Episode 5 of 12");
    expect(progressLabel("manga", 5, null)).toBe("Chapter 5");
    expect(progressLabel("anime", 0, 12)).toBe("Not started");
  });
});

describe("unlock preview", () => {
  it("counts the posts up to and including the new episode", () => {
    expect(unlockCount(locked, 7)).toBe(0);
    expect(unlockCount(locked, 12)).toBe(6);
    expect(unlockCount([], 12)).toBe(0);
  });

  it("says what will open", () => {
    expect(unlockQuestion("anime", locked, 12)).toBe(
      "This unlocks posts up to episode 12. 6 posts will open.",
    );
    expect(unlockQuestion("manga", undefined, 12)).toBe("This unlocks posts up to chapter 12.");
  });
});

describe("needsUnlockConfirmation", () => {
  it("asks only when going up opens posts", () => {
    expect(needsUnlockConfirmation(locked, 5, 8)).toBe(true);
    expect(needsUnlockConfirmation(locked, 5, 7)).toBe(false);
    expect(needsUnlockConfirmation(locked, 5, 5)).toBe(false);
    expect(needsUnlockConfirmation(locked, 30, 25)).toBe(false);
  });

  it("asks when it isn't known what is locked", () => {
    expect(needsUnlockConfirmation(undefined, 5, 6)).toBe(true);
    expect(needsUnlockConfirmation(undefined, 5, 4)).toBe(false);
  });
});

describe("progressSavedText", () => {
  it("says what opened or locked", () => {
    expect(progressSavedText("anime", locked, 5, 8)).toBe("2 posts unlocked, up to episode 8.");
    expect(progressSavedText("anime", locked, 5, 7)).toBe("Progress saved: episode 7.");
    expect(progressSavedText("manga", locked, 5, 3)).toBe("Posts after chapter 3 are locked again.");
    expect(progressSavedText("anime", locked, 5, 0)).toContain("locked again");
  });
});

describe("isNewlyUnlocked", () => {
  const reveal = { fromUnit: 5, shownIds: new Set(["own"]) };

  it("is true only for posts that just opened", () => {
    expect(isNewlyUnlocked({ id: "a", unlockUnit: 8 }, reveal)).toBe(true);
    expect(isNewlyUnlocked({ id: "own", unlockUnit: 8 }, reveal)).toBe(false);
    expect(isNewlyUnlocked({ id: "old", unlockUnit: 5 }, reveal)).toBe(false);
    expect(isNewlyUnlocked({ id: "a", unlockUnit: 8 }, null)).toBe(false);
  });
});

it("links to the vault and to posting in it", () => {
  expect(vaultHref("alpha", 7)).toBe("/clan/alpha/vaults/7");
  expect(postInVaultHref("alpha", 7)).toBe("/create-post?clan=alpha&vault=7");
});
