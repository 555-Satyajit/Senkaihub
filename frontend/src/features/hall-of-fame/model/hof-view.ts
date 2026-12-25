import { apexTabHref } from "./apex-tabs";
import type { ApexPeriodType, HofPeriod } from "./apex-types";

/** What the Hall of Fame tab shows. It lives in the URL, in the format of apexChampionHref. */
export interface HofView {
  periodType: ApexPeriodType;
  /** Undefined means the latest closed period, which the server picks. */
  periodKey: string | undefined;
  /** A category's slug, or "all". */
  scope: string;
}

export const ALL_SCOPES = "all";

export const HOF_PERIOD_TYPES: readonly { value: ApexPeriodType; label: string }[] = [
  { value: "weekly", label: "Weekly" },
  { value: "monthly", label: "Monthly" },
  { value: "yearly", label: "Yearly" },
];

const KEY_FORMATS: Record<ApexPeriodType, RegExp> = {
  weekly: /^\d{4}-W(0[1-9]|[1-4]\d|5[0-3])$/,
  monthly: /^\d{4}-(0[1-9]|1[0-2])$/,
  yearly: /^\d{4}$/,
};
const SLUG = /^[-\w]{1,80}$/;

export function parseHofPeriodType(value: string | null | undefined): ApexPeriodType {
  return HOF_PERIOD_TYPES.find((type) => type.value === value)?.value ?? "weekly";
}

/** The view a /apex URL asks for. Anything malformed falls back to its default. */
export function parseHofView(search: string): HofView {
  const params = new URLSearchParams(search);
  const periodType = parseHofPeriodType(params.get("period"));
  const key = params.get("key") ?? "";
  const scope = params.get("scope") ?? "";
  return {
    periodType,
    periodKey: KEY_FORMATS[periodType].test(key) ? key : undefined,
    scope: SLUG.test(scope) ? scope : ALL_SCOPES,
  };
}

/** The /apex URL of a view. Defaults are left out, so "latest" stays the latest when shared. */
export function hofViewHref(view: HofView, currentSearch: string = ""): string {
  const params = new URLSearchParams(currentSearch);
  params.set("period", view.periodType);
  if (view.periodKey) params.set("key", view.periodKey);
  else params.delete("key");
  if (view.scope !== ALL_SCOPES) params.set("scope", view.scope);
  else params.delete("scope");
  return apexTabHref("hall-of-fame", params.toString());
}

/** Whether the URL names a period key that parseHofView had to drop. */
export function hasBrokenPeriodKey(search: string): boolean {
  return new URLSearchParams(search).has("key") && !parseHofView(search).periodKey;
}

/** The newest listed period before `periodKey`. Keys of one type sort by date. */
export function previousPeriodKey(
  periods: readonly HofPeriod[],
  periodKey: string,
): string | undefined {
  return periods
    .map((period) => period.periodKey)
    .filter((key) => key < periodKey)
    .sort()
    .at(-1);
}

/** The keys the period picker offers, newest first. The one on screen is always among them. */
export function periodOptions(
  periods: readonly HofPeriod[],
  shownKey: string | undefined,
): string[] {
  const keys = new Set(periods.map((period) => period.periodKey));
  if (shownKey) keys.add(shownKey);
  return [...keys].sort().reverse();
}
