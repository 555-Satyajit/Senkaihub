import type { ApexLane, ApexPeriodType } from "../model/apex-types";

export const apexKeys = {
  /** Prefix of every gallery query. */
  galleries: ["apex", "gallery"] as const,
  gallery: (category: string, lane: ApexLane) => ["apex", "gallery", category, lane] as const,
  galleryCategories: ["apex", "gallery-categories"] as const,
  /** Prefix of every Hall of Fame page. */
  hallsOfFame: ["apex", "hall-of-fame"] as const,
  hallOfFame: (periodType: ApexPeriodType, periodKey: string | undefined, scope: string) =>
    ["apex", "hall-of-fame", periodType, periodKey ?? "latest", scope] as const,
  hofPeriods: (periodType: ApexPeriodType, scope: string) =>
    ["apex", "hof-periods", periodType, scope] as const,
};
