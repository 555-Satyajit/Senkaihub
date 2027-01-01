import { describe, expect, it } from "vitest";
import { avatarLabel, avatarPage, nextAvatarOffset, AVATAR_COUNT } from "./avatars";
import { accountRefusal, onboardingSubmitError } from "./onboarding-errors";
import { isUsernameWellFormed, onboardingSchema } from "./onboarding-schema";
import { describeAvailability } from "./username-availability";
import { suggestUsername } from "./username-suggestions";

describe("onboardingSchema", () => {
  const valid = { username: "KuroSage_7", avatarUrl: "/avatars/3.svg", acceptTerms: true,
    dateOfBirth: { month: "1", day: "2", year: "2000" } };

  it("accepts a complete profile", () => {
    expect(onboardingSchema.safeParse(valid).success).toBe(true);
  });

  it("requires accepting the terms", () => {
    const result = onboardingSchema.safeParse({ ...valid, acceptTerms: false });
    expect(result.success).toBe(false);
  });

  it.each(["ab", "has space", "x".repeat(25), "émoji"])("rejects %s", (username) => {
    expect(isUsernameWellFormed(username)).toBe(false);
  });

  it("generated suggestions always pass the rules", () => {
    for (let i = 0; i < 200; i++) expect(isUsernameWellFormed(suggestUsername())).toBe(true);
    expect(isUsernameWellFormed(suggestUsername(() => 0.9999))).toBe(true);
  });
});

describe("onboardingSubmitError", () => {
  it("maps server codes to the field that caused them", () => {
    expect(onboardingSubmitError({ code: "username_taken", message: "Taken." })).toEqual({
      field: "username",
      message: "Taken.",
    });
    expect(onboardingSubmitError({ code: "invalid_avatar", message: "Bad." }).field).toBe(
      "avatarUrl",
    );
    expect(onboardingSubmitError({ code: "terms_not_accepted", message: "No." }).field).toBe(
      "acceptTerms",
    );
  });

  it("tells a refused account from an ordinary error", () => {
    const refused = (code: string) => accountRefusal({ code, message: "Too young." });
    expect(refused("under_minimum_age")).toEqual({ message: "Too young.", isLocked: false });
    expect(refused("account_locked")).toEqual({ message: "Too young.", isLocked: true });
    expect(refused("invalid_date_of_birth")).toBeNull();
    expect(onboardingSubmitError({ code: "invalid_date_of_birth", message: "No." }).field).toBe(
      "dateOfBirth",
    );
  });

  it("falls back to a form-level message for unknown or network errors", () => {
    expect(onboardingSubmitError({ code: "server_error", message: "Oops." }).field).toBe("root");
    expect(onboardingSubmitError(new TypeError("Failed to fetch")).field).toBe("root");
  });
});

describe("describeAvailability", () => {
  const base = { wellFormed: true, pending: false, isError: false };

  it("stays quiet for malformed names", () => {
    expect(describeAvailability({ ...base, wellFormed: false }).status).toBe("idle");
  });

  it("reports checking, available, and unavailable states", () => {
    expect(describeAvailability({ ...base, pending: true }).status).toBe("checking");
    expect(describeAvailability({ ...base, result: { available: true } }).status).toBe("available");
    const taken = describeAvailability({ ...base, result: { available: false, reason: "taken" } });
    expect(taken).toEqual({ status: "unavailable", message: "That username is taken. Try another." });
  });
});

describe("avatars", () => {
  it("pages wrap past the last avatar", () => {
    const page = avatarPage(AVATAR_COUNT - 2, 4);
    expect(page).toEqual(["/avatars/379.svg", "/avatars/380.svg", "/avatars/1.svg", "/avatars/2.svg"]);
    expect(nextAvatarOffset(AVATAR_COUNT - 4, 16)).toBe(12);
    expect(avatarLabel("/avatars/12.svg")).toBe("Avatar 12");
  });
});
