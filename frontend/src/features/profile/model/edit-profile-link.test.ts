import { expect, it } from "vitest";
import { EDIT_PROFILE_PATH, isEditLink, withoutEditParam } from "./edit-profile-link";

it("opens the dialog from the link, and not again once it was closed", () => {
  const opened = new URL(EDIT_PROFILE_PATH, "https://senkai.test");
  expect(isEditLink(opened.searchParams)).toBe(true);
  const closed = withoutEditParam(`${opened.href}&tab=posts#top`);
  expect(closed).toBe("/profile?tab=posts#top");
  expect(isEditLink(new URL(closed, opened).searchParams)).toBe(false);
});
