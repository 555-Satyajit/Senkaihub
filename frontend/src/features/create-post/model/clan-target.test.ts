import { describe, expect, it } from "vitest";
import {
  parseVaultId,
  resolveTarget,
  resolveVaultTarget,
  targetPayload,
  type PostTarget,
} from "./clan-target";

const alpha = { slug: "alpha", name: "Alpha", tag: "ALP" };
const beta = { slug: "beta", name: "Beta", tag: "BET" };
const inAlpha = { clan: alpha, isKnown: true };
const noClan = { clan: null, isKnown: true };
const unknown = { clan: null, isKnown: false };

describe("resolveTarget", () => {
  it("is the public feed unless something else is asked for", () => {
    expect(resolveTarget(null, null, inAlpha)).toEqual({ status: "public" });
    expect(resolveTarget({ kind: "public" }, "alpha", inAlpha)).toEqual({ status: "public" });
  });

  it("preselects the clan in the address only if it is theirs", () => {
    expect(resolveTarget(null, "alpha", inAlpha)).toEqual({ status: "clan", clan: alpha });
    expect(resolveTarget(null, "beta", inAlpha)).toEqual({ status: "public" });
    expect(resolveTarget(null, "alpha", noClan)).toEqual({ status: "public" });
  });

  it("waits instead of falling back to the public feed while their clan is unknown", () => {
    expect(resolveTarget(null, "alpha", unknown)).toEqual({ status: "loading" });
  });

  it("never turns a picked clan into a public post", () => {
    const picked = { kind: "clan", clan: alpha } as const;
    expect(resolveTarget(picked, null, inAlpha)).toEqual({ status: "clan", clan: alpha });
    expect(resolveTarget(picked, null, noClan)).toEqual({ status: "left", clan: alpha });
    expect(resolveTarget(picked, null, { clan: beta, isKnown: true }).status).toBe("left");
    expect(resolveTarget(picked, null, unknown).status).toBe("clan");
  });
});

describe("targetPayload", () => {
  const clan: PostTarget = { status: "clan", clan: alpha };

  it("sends the clan and audience", () => {
    expect(targetPayload(clan, { membersOnly: false, gallery: true })).toEqual({
      clan_slug: "alpha",
      audience: "public",
      include_in_gallery: true,
      vault_id: null,
      unlock_unit: null,
    });
    expect(targetPayload(clan, { membersOnly: true, gallery: false }).audience).toBe("clan");
  });

  it("never sends members-only and the gallery together", () => {
    expect(targetPayload(clan, { membersOnly: true, gallery: true })).toEqual({
      clan_slug: "alpha",
      audience: "clan",
      include_in_gallery: false,
      vault_id: null,
      unlock_unit: null,
    });
  });

  it("ignores the members-only switch without a clan", () => {
    expect(targetPayload({ status: "public" }, { membersOnly: true, gallery: true })).toEqual({
      clan_slug: null,
      audience: "public",
      include_in_gallery: true,
      vault_id: null,
      unlock_unit: null,
    });
  });
});

describe("a vault in the address", () => {
  const vault = {
    id: 7,
    series: {
      id: 1,
      title: "Frieren",
      title_native: "",
      kind: "anime" as const,
      subtype: "tv",
      status: "finished" as const,
      poster_url: "",
      blur_data_url: "",
      accent_color: "",
      total_units: 28,
      total_confirmed: true,
    },
    my_unit: 5,
    unlocked_count: 0,
    locked_count: 0,
  };
  const unknownVault = { vault: null, isMissing: false, error: null };

  it("is used once it is found", () => {
    expect(resolveVaultTarget("alpha", { ...unknownVault, vault })).toEqual({
      status: "vault",
      clanSlug: "alpha",
      vault,
    });
  });

  it("never turns into another kind of post when it can't be loaded", () => {
    const status = (slug: string | null, lookup: Parameters<typeof resolveVaultTarget>[1]) =>
      resolveVaultTarget(slug, lookup).status;
    expect(status("alpha", unknownVault)).toBe("vault-loading");
    expect(status("alpha", { ...unknownVault, error: new Error("down") })).toBe("vault-failed");
    expect(status("alpha", { ...unknownVault, isMissing: true })).toBe("vault-missing");
    expect(status(null, { ...unknownVault, vault })).toBe("vault-missing");
  });

  it("only takes a number", () => {
    expect(parseVaultId("7")).toBe(7);
    for (const value of ["", "0", "-1", "7a", "1e3", "99999999999999999999"]) {
      expect(parseVaultId(value)).toBeNull();
    }
  });

  it("decides the clan, the audience and the gallery", () => {
    const target: PostTarget = { status: "vault", clanSlug: "alpha", vault };
    expect(targetPayload(target, { membersOnly: false, gallery: true, unlockUnit: 12 })).toEqual({
      clan_slug: "alpha",
      audience: "clan",
      include_in_gallery: false,
      vault_id: 7,
      unlock_unit: 12,
    });
  });
});
