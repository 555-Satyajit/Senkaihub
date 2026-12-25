import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import type { Profile } from "../api/profile-api";
import { BANNER_COUNT, BANNER_OPTIONS, bannerLabel } from "./banners";
import { editProfileDefaults, editProfileSchema, toProfileUpdate } from "./edit-profile-schema";
import { profileLoadState, profileSaveError } from "./profile-errors";
import { isOwnProfile, profileTarget, toProfileView } from "./profile-view";

const profile: Profile = {
  username: "gojo",
  display_name: "Satoru Gojo",
  bio: "The strongest.",
  avatar_url: "/avatars/1.svg",
  banner_url: "/banners/2.svg",
  is_private: false,
  shards_earned: 12500,
  followers_count: 2500,
  following_count: 3,
  is_following: false,
  is_verified_artist: false,
  artist_links: [],
  date_joined: "2026-12-01T00:00:00Z",
};

describe("toProfileView", () => {
  it("maps API fields and leaves unbuilt sections empty", () => {
    const view = toProfileView(profile);
    expect(view).toMatchObject({
      name: "Satoru Gojo",
      handle: "@gojo",
      bannerImage: "/banners/2.svg",
      followers: "2,500",
      following: "3",
      shardsEarned: "12,500",
      clanName: "",
      level: "",
    });
    expect(view.posts).toEqual([]);
    expect(view.achievements).toEqual([]);
  });

  it("marks only verified artists as verified", () => {
    expect(toProfileView(profile).isVerifiedArtist).toBe(false);
    expect(toProfileView({ ...profile, is_verified_artist: true }).isVerifiedArtist).toBe(true);
  });

  it("falls back to the username when there is no display name", () => {
    expect(toProfileView({ ...profile, display_name: "" }).name).toBe("gojo");
  });
});

describe("isOwnProfile / profileTarget", () => {
  it("treats /profile as your own and compares /profile/<name> case-insensitively", () => {
    expect(isOwnProfile("Gojo", undefined)).toBe(true);
    expect(isOwnProfile("Gojo", "gojo")).toBe(true);
    expect(isOwnProfile("Gojo", "sukuna")).toBe(false);
    expect(isOwnProfile(undefined, "gojo")).toBe(false);
  });

  it("targets the route username, or yours on /profile", () => {
    expect(profileTarget("gojo", "sukuna")).toBe("sukuna");
    expect(profileTarget("gojo", undefined)).toBe("gojo");
    expect(profileTarget(undefined, undefined)).toBeUndefined();
  });
});

describe("editProfileSchema / toProfileUpdate", () => {
  const initial = editProfileDefaults(profile);

  it("rejects over-long display names and bios", () => {
    expect(editProfileSchema.safeParse({ ...initial, displayName: "x".repeat(51) }).success).toBe(false);
    expect(editProfileSchema.safeParse({ ...initial, bio: "x".repeat(301) }).success).toBe(false);
    expect(editProfileSchema.safeParse(initial).success).toBe(true);
  });

  it("sends only the fields that changed", () => {
    expect(toProfileUpdate(initial, initial)).toEqual({});
    expect(toProfileUpdate(initial, { ...initial, bio: "New", bannerUrl: "" })).toEqual({
      bio: "New",
      banner_url: "",
    });
  });
});

describe("profileLoadState", () => {
  it("tells private, missing, and failed profiles apart", () => {
    expect(profileLoadState(new ApiRequestError(403, { code: "private_profile", message: "" }))).toBe(
      "private",
    );
    expect(profileLoadState(new ApiRequestError(404, { code: "not_found", message: "" }))).toBe(
      "not_found",
    );
    expect(profileLoadState(new ApiRequestError(500, null))).toBe("error");
    expect(profileLoadState(new TypeError("Failed to fetch"))).toBe("error");
  });
});

describe("profileSaveError", () => {
  it("routes rule errors to their field", () => {
    const error = new ApiRequestError(400, { code: "invalid_banner", message: "Pick one." });
    expect(profileSaveError(error)).toEqual({ field: "bannerUrl", message: "Pick one." });
  });

  it("routes validation errors to the first known field", () => {
    const error = new ApiRequestError(422, {
      code: "validation_error",
      message: "Some fields are invalid.",
      fields: { bio: ["String should have at most 300 characters"] },
    });
    expect(profileSaveError(error)).toEqual({
      field: "bio",
      message: "String should have at most 300 characters",
    });
  });

  it("falls back to a root message for sign-out and network failures", () => {
    expect(profileSaveError(new ApiRequestError(401, null)).field).toBe("root");
    expect(profileSaveError(new TypeError("Failed to fetch")).field).toBe("root");
  });
});

describe("banners", () => {
  it("offers the default plus every preset", () => {
    expect(BANNER_OPTIONS).toHaveLength(BANNER_COUNT + 1);
    expect(bannerLabel(BANNER_OPTIONS[0])).toBe("Default banner");
    expect(bannerLabel("/banners/3.svg")).toBe("Banner 3");
  });
});
