import type { ClanFocus } from "./clan";

const DEFAULT_SLUG = "general";

/** What the server uses for a clan that didn't choose: "general", or else the first. */
export function defaultFocus(focuses: ClanFocus[]): ClanFocus | null {
  return focuses.find(({ slug }) => slug === DEFAULT_SLUG) ?? focuses[0] ?? null;
}

/** The tags to choose from, with the clan's own one even after it was retired. */
export function focusChoices(focuses: ClanFocus[], current: ClanFocus | null): ClanFocus[] {
  if (!current || focuses.some(({ slug }) => slug === current.slug)) return focuses;
  return [...focuses, current];
}
