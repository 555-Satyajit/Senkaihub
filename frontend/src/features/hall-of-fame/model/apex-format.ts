import type { ApexChampion, ApexPeriodType, ApiApexChampion } from "./apex-types";

const MONTH_FORMATTER = new Intl.DateTimeFormat("en-US", {
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

/** Map an API `ApexChampionOut` payload to the frontend `ApexChampion` model. */
export function mapApiApexChampion(raw: ApiApexChampion | null | undefined): ApexChampion | null {
  if (!raw) return null;
  return {
    count: raw.count,
    bestRank: raw.best_rank,
    latestPeriodType: raw.latest_period_type,
    latestPeriodKey: raw.latest_period_key,
  };
}

/**
 * Format an Apex period key into a human-readable label:
 * - weekly:  "2026-W50" -> "Week 50, 2026"
 * - monthly: "2026-12"  -> "December 2026"
 * - yearly:  "2026"     -> "2026"
 */
export function formatPeriodLabel(periodType: ApexPeriodType, periodKey: string): string {
  if (periodType === "weekly") {
    const match = /^(\d{4})-W(\d{1,2})$/i.exec(periodKey);
    if (match) {
      const year = match[1];
      const week = Number(match[2]);
      return `Week ${week}, ${year}`;
    }
    return periodKey;
  }

  if (periodType === "monthly") {
    const match = /^(\d{4})-(\d{2})$/.exec(periodKey);
    if (match) {
      const year = Number(match[1]);
      const month = Number(match[2]);
      if (month >= 1 && month <= 12) {
        return MONTH_FORMATTER.format(new Date(Date.UTC(year, month - 1, 1)));
      }
    }
    return periodKey;
  }

  return periodKey;
}

/** Format the accessible tooltip summary for an Apex Champion badge. */
export function formatChampionTooltip(champion: ApexChampion): string {
  const unit = champion.count === 1 ? "placement" : "placements";
  const periodLabel = formatPeriodLabel(champion.latestPeriodType, champion.latestPeriodKey);
  return `${champion.count} Hall of Fame ${unit} · best #${champion.bestRank} · latest ${periodLabel}`;
}

/** Build the deep-link URL to the champion's latest Hall of Fame period. */
export function apexChampionHref(champion: ApexChampion): string {
  const params = new URLSearchParams({
    tab: "hall-of-fame",
    period: champion.latestPeriodType,
    key: champion.latestPeriodKey,
  });
  return `/apex?${params.toString()}`;
}
