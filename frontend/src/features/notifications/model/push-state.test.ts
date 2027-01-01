import { describe, expect, it } from "vitest";
import {
  isAppleMobile,
  openedNotificationId,
  pushState,
  withoutOpenedParam,
  type PushBrowser,
} from "./push-state";

const browser: PushBrowser = {
  needsInstall: false,
  isSupported: true,
  permission: "default",
  isSubscribed: false,
};

describe("pushState", () => {
  it.each<[string, Partial<PushBrowser>, string]>([
    ["never asked", {}, "off"],
    ["allowed but turned off", { permission: "granted" }, "off"],
    ["turned on", { permission: "granted", isSubscribed: true }, "on"],
    ["permission taken back", { permission: "default", isSubscribed: true }, "off"],
    ["refused", { permission: "denied", isSubscribed: true }, "blocked"],
    ["an old browser", { isSupported: false }, "unsupported"],
    ["a tab on an iPhone", { needsInstall: true, isSupported: false }, "needs-install"],
  ])("%s", (_, fields, state) => {
    expect(pushState({ ...browser, ...fields })).toBe(state);
  });
});

it("knows an iPad from a Mac", () => {
  const mac = { userAgent: "Macintosh; Intel Mac OS X 10_15_7", platform: "MacIntel" };
  expect(isAppleMobile({ ...mac, maxTouchPoints: 5 })).toBe(true);
  expect(isAppleMobile({ ...mac, maxTouchPoints: 0 })).toBe(false);
  const iphone = { userAgent: "iPhone; CPU iPhone OS 18_0", platform: "iPhone" };
  expect(isAppleMobile({ ...iphone, maxTouchPoints: 5 })).toBe(true);
  const android = { userAgent: "Linux; Android 15; Pixel 9", platform: "Linux armv81" };
  expect(isAppleMobile({ ...android, maxTouchPoints: 5 })).toBe(false);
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
