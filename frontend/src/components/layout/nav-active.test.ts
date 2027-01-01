import { describe, expect, it } from "vitest";
import { isNavItemActive } from "./nav-active";

describe("isNavItemActive", () => {
  it("marks Clans on the directory and on a clan's page", () => {
    expect(isNavItemActive("/clans", "/clans")).toBe(true);
    expect(isNavItemActive("/clans", "/clan/shadow-garden")).toBe(true);
    expect(isNavItemActive("/clans", "/wars")).toBe(true);
    expect(isNavItemActive("/clans", "/feed")).toBe(false);
  });

  it("keeps the other links on their exact page", () => {
    expect(isNavItemActive("/feed", "/")).toBe(true);
    expect(isNavItemActive("/apex", "/apex")).toBe(true);
    expect(isNavItemActive("/apex", "/apex/winners")).toBe(false);
    expect(isNavItemActive("/feed", null)).toBe(false);
  });
});
