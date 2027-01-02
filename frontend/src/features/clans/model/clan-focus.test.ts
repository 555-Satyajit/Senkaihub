import { describe, expect, it } from "vitest";
import { defaultFocus, focusChoices } from "./clan-focus";

const art = { slug: "art", name: "Art" };
const general = { slug: "general", name: "General" };
const retired = { slug: "old", name: "Old" };

describe("focus tags", () => {
  it("defaults to general, or else to the first, as the server does", () => {
    expect(defaultFocus([art, general])).toBe(general);
    expect(defaultFocus([art])).toBe(art);
    expect(defaultFocus([])).toBeNull();
  });

  it("keeps offering a clan its own retired tag", () => {
    expect(focusChoices([art, general], retired)).toEqual([art, general, retired]);
    expect(focusChoices([art, general], art)).toEqual([art, general]);
    expect(focusChoices([art], null)).toEqual([art]);
  });
});
