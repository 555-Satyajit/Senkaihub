import { describe, expect, it } from "vitest";
import { getSampleClanDetail } from "./sample-clan-details";
import { sampleClans } from "./clan-types";

describe("getSampleClanDetail", () => {
  it("returns undefined for an unknown id so the route can 404", () => {
    expect(getSampleClanDetail("does-not-exist")).toBeUndefined();
  });

  it("returns each listed clan with its own identity", () => {
    for (const clan of sampleClans) {
      const detail = getSampleClanDetail(clan.id);
      expect(detail?.id).toBe(clan.id);
      expect(detail?.name).toBe(clan.name);
    }
  });
});
