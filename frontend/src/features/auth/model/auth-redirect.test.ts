import { describe, expect, it } from "vitest";
import {
  loginPath,
  postSignInPath,
  safeNextPath,
  shouldRedirectToOnboarding,
  signInErrorMessage,
} from "./auth-redirect";

describe("safeNextPath", () => {
  it.each([
    [null, "/feed"],
    ["", "/feed"],
    ["https://evil.test", "/feed"],
    ["//evil.test", "/feed"],
    ["/\\evil.test", "/feed"],
    ["/login", "/feed"],
    ["/login?next=/x", "/feed"],
    ["/clan/7?tab=chat", "/clan/7?tab=chat"],
  ])("%s -> %s", (input, expected) => {
    expect(safeNextPath(input)).toBe(expected);
  });
});

describe("loginPath", () => {
  it("comes back to the same page, query included", () => {
    const query = loginPath("/clans?focus=art&sort=members").split("?")[1];
    expect(new URLSearchParams(query).get("next")).toBe("/clans?focus=art&sort=members");
  });

  it("never sends anyone to another site", () => {
    expect(loginPath("//evil.test")).toBe("/login?next=%2Ffeed");
  });
});

describe("postSignInPath", () => {
  it("sends new users to onboarding and keeps their destination", () => {
    expect(postSignInPath({ needs_onboarding: true }, "/clan/7")).toBe(
      "/onboarding?next=%2Fclan%2F7",
    );
  });

  it("sends onboarded users straight to their destination", () => {
    expect(postSignInPath({ needs_onboarding: false }, "/clan/7")).toBe("/clan/7");
    expect(postSignInPath({ needs_onboarding: false }, "//evil.test")).toBe("/feed");
  });
});

describe("shouldRedirectToOnboarding", () => {
  const pending = { needs_onboarding: true };

  it("ignores guests and onboarded users", () => {
    expect(shouldRedirectToOnboarding(null, "/feed")).toBe(false);
    expect(shouldRedirectToOnboarding({ needs_onboarding: false }, "/feed")).toBe(false);
  });

  it("redirects pending users except on exempt pages", () => {
    expect(shouldRedirectToOnboarding(pending, "/feed")).toBe(true);
    expect(shouldRedirectToOnboarding(pending, "/onboarding")).toBe(false);
    expect(shouldRedirectToOnboarding(pending, "/login")).toBe(false);
    for (const path of ["/terms", "/privacy", "/guidelines", "/support"]) {
      expect(shouldRedirectToOnboarding(pending, path)).toBe(false);
    }
    expect(shouldRedirectToOnboarding(pending, "/onboarding-tips")).toBe(true);
  });
});

describe("signInErrorMessage", () => {
  it("explains cancellation separately from other failures", () => {
    expect(signInErrorMessage(null)).toBeNull();
    expect(signInErrorMessage("cancelled")).toMatch(/cancelled/);
    expect(signInErrorMessage("account_locked")).toMatch(/locked.*support@/);
    expect(signInErrorMessage("account_deleted")).toMatch(/was deleted/);
    expect(signInErrorMessage("social")).toMatch(/didn't complete/);
  });
});
