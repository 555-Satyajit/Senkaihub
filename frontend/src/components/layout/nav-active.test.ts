import { describe, expect, it } from "vitest";
import { isNavItemActive } from "./nav-active";

describe("isNavItemActive", () => {
  it("marks Clans on the directory and on a clan's page", () => {
    expect(isNavItemActive("/clans", "/clans")).toBe(true);
    expect(isNavItemActive("/clans", "/clan/shadow-garden")).toBe(true);
    expect(isNavItemActive("/clans", "/wars")).toBe(true);
    expect(isNavItemActive("/clans", "/feed")).toBe(false);
  });

  it("marks Chronicles on /chronicles, sub-pages, and /tracker", () => {
    expect(isNavItemActive("/chronicles", "/chronicles")).toBe(true);
    expect(isNavItemActive("/chronicles", "/chronicles/42")).toBe(true);
    expect(isNavItemActive("/chronicles", "/tracker")).toBe(true);
    expect(isNavItemActive("/chronicles", "/feed")).toBe(false);
  });

  it("keeps the other links on their exact page", () => {
    expect(isNavItemActive("/feed", "/")).toBe(true);
    expect(isNavItemActive("/apex", "/apex")).toBe(true);
    expect(isNavItemActive("/apex", "/apex/winners")).toBe(false);
    expect(isNavItemActive("/feed", null)).toBe(false);
  });
});
