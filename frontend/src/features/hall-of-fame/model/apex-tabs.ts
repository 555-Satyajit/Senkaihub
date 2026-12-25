import type { ApexLane, ApexMainTab } from "./apex-types";

/** The main tab named by `?tab=`; the gallery for anything else. */
export function parseApexTab(value: string | null | undefined): ApexMainTab {
  return value === "hall-of-fame" ? "hall-of-fame" : "gallery";
}

/** The /apex URL for a tab. Other parameters stay, such as a Hall of Fame link's period. */
export function apexTabHref(tab: ApexMainTab, currentSearch: string = ""): string {
  const params = new URLSearchParams(currentSearch);
  params.set("tab", tab);
  return `/apex?${params.toString()}`;
}

export const APEX_LANES: readonly { value: ApexLane; label: string }[] = [
  { value: "trending", label: "Trending" },
  { value: "top", label: "All-Time Top" },
];
