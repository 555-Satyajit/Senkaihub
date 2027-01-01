import { describe, expect, it } from "vitest";
import { LOCKED_POST_METADATA, vaultLockOf } from "./locked-post";

const vault = {
  clan_slug: "alpha",
  vault_id: 7,
  series_title: "Frieren",
  series_kind: "anime",
  unlock_unit: 12,
};

describe("vaultLockOf", () => {
  it("reads the lock from a vault_locked answer only", () => {
    expect(vaultLockOf({ code: "vault_locked", message: "Locked", vault })).toEqual(vault);
    expect(vaultLockOf({ code: "post_not_found", message: "Gone", vault })).toBeNull();
    expect(vaultLockOf({ code: "vault_locked", message: "Locked" })).toBeNull();
    expect(vaultLockOf(null)).toBeNull();
  });
});

it("names neither the series nor the episode in a link preview", () => {
  const text = JSON.stringify(LOCKED_POST_METADATA);
  expect(text).not.toMatch(/frieren|\d/i);
});
