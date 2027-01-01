import { expect, it } from "vitest";
import { GROUP_CARDS, GROUP_TEXT, pauseView, withChange, type NotificationSettings } from "./notification-settings";

const settings: NotificationSettings = {
  groups: [
    { group: "comments", choice: "popup", choices: ["popup", "bell", "off"] },
    { group: "followers", choice: "bell", choices: ["popup", "bell", "off"] },
  ],
  pause: { is_paused: false, until: null },
  quiet_hours: { is_on: false, start: "23:00", end: "07:00", time_zone: "UTC" },
  hide_details: false,
};
const until = "2027-01-02T21:30:00Z";

it("has every group on exactly one card", () => {
  const onCards = GROUP_CARDS.flatMap((card) => card.groups);
  expect(onCards.toSorted()).toEqual(Object.keys(GROUP_TEXT).toSorted());
});

it("puts a change on top and keeps the rest", () => {
  const changed = [{ groups: { comments: "off" as const } }, { hide_details: true }].reduce(
    withChange,
    settings,
  );
  expect(changed.groups.map((row) => row.choice)).toEqual(["off", "bell"]);
  expect(changed.hide_details).toBe(true);
  expect(changed.quiet_hours).toEqual(settings.quiet_hours);
  expect(settings.groups[0].choice).toBe("popup");
});

it.each([
  [{ is_paused: false, until: null }, false, "off", /^Not paused$/],
  [{ is_paused: true, until: null }, false, "until_on", /^Paused$/],
  [{ is_paused: true, until }, false, "timed", /^Until \d/],
  [{ is_paused: true, until }, true, "off", /^Not paused$/],
])("shows the pause %o, over: %s", (pause, hasEnded, value, label) => {
  const view = pauseView({ ...settings, pause }, hasEnded);
  expect(view.value).toBe(value);
  expect(view.label).toMatch(label);
});

it("shows a pause that was just picked before the server answers", () => {
  const shown = withChange({ ...settings, pause: { is_paused: true, until } }, { pause: "1h" });
  expect(pauseView(shown, true)).toEqual({ value: "1h", label: "For 1 hour" });
});
