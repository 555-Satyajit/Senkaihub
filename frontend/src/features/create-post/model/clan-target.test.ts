import { describe, expect, it } from "vitest";
import { resolveTarget, targetPayload, type PostTarget } from "./clan-target";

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
    });
    expect(targetPayload(clan, { membersOnly: true, gallery: false }).audience).toBe("clan");
  });

  it("never sends members-only and the gallery together", () => {
    expect(targetPayload(clan, { membersOnly: true, gallery: true })).toEqual({
      clan_slug: "alpha",
      audience: "clan",
      include_in_gallery: false,
    });
  });

  it("ignores the members-only switch without a clan", () => {
    expect(targetPayload({ status: "public" }, { membersOnly: true, gallery: true })).toEqual({
      clan_slug: null,
      audience: "public",
      include_in_gallery: true,
    });
  });
});
