// Preset banners live at /public/banners/1.svg ... /public/banners/8.svg.
// Keep in sync with BANNER_COUNT in backend apps/users/services.py.
export const BANNER_COUNT = 8;

/** The API stores an empty banner_url for "use the default banner". */
export const DEFAULT_BANNER_URL = "";

export function bannerUrl(index: number): string {
  return `/banners/${index}.svg`;
}

/** Every choice the banner picker offers, starting with the default. */
export const BANNER_OPTIONS: string[] = [
  DEFAULT_BANNER_URL,
  ...Array.from({ length: BANNER_COUNT }, (_, i) => bannerUrl(i + 1)),
];

/** Accessible name for a banner option, e.g. "Banner 3". */
export function bannerLabel(url: string): string {
  if (url === DEFAULT_BANNER_URL) return "Default banner";
  const match = /\/banners\/(\d+)\.svg$/.exec(url);
  return match ? `Banner ${match[1]}` : "Banner";
}

/** Whether a banner URL is the default or one of the presets, as opposed to a user upload. */
export function isPresetBanner(url: string): boolean {
  return BANNER_OPTIONS.includes(url);
}
