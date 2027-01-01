import { describe, expect, it } from "vitest";
import {
  openedNotificationId,
  pushState,
  withoutOpenedParam,
  type PushBrowser,
} from "./push-state";

const browser: PushBrowser = { isSupported: true, permission: "default", isSubscribed: false };

describe("pushState", () => {
  it.each<[string, Partial<PushBrowser>, string]>([
    ["never asked", {}, "off"],
    ["allowed but turned off", { permission: "granted" }, "off"],
    ["turned on", { permission: "granted", isSubscribed: true }, "on"],
    ["permission taken back", { permission: "default", isSubscribed: true }, "off"],
    ["refused", { permission: "denied", isSubscribed: true }, "blocked"],
    ["an old browser", { isSupported: false }, "unsupported"],
  ])("%s", (_, fields, state) => {
    expect(pushState({ ...browser, ...fields })).toBe(state);
  });
});

it("reads only real ids from the address", () => {
  expect(openedNotificationId("12")).toBe(12);
  for (const value of [null, "", "0", "-1", "1.5", "abc", "99999999999999999999"]) {
    expect(openedNotificationId(value)).toBeNull();
  }
});

it("takes only its own parameter out of the address", () => {
  expect(withoutOpenedParam("https://senkai.test/clan/a?tab=wars&notification=3#top")).toBe(
    "/clan/a?tab=wars#top",
  );
  expect(withoutOpenedParam("https://senkai.test/post/1?notification=3")).toBe("/post/1");
});
