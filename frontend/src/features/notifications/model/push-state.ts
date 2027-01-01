/** What the on/off control can be. */
export type PushState = "unsupported" | "blocked" | "off" | "on";

export interface PushBrowser {
  isSupported: boolean;
  permission: NotificationPermission;
  /** This person turned it on here, and it still holds. */
  isSubscribed: boolean;
}

export function pushState(browser: PushBrowser): PushState {
  if (!browser.isSupported) return "unsupported";
  if (browser.permission === "denied") return "blocked";
  return browser.permission === "granted" && browser.isSubscribed ? "on" : "off";
}

/** What public/sw.js adds to the address it opens, so that the page can mark it as read. */
export const OPENED_PARAM = "notification";

export function openedNotificationId(value: string | null): number | null {
  if (!value || !/^[1-9]\d*$/.test(value)) return null;
  const id = Number(value);
  return Number.isSafeInteger(id) ? id : null;
}

/** The same address without that parameter. */
export function withoutOpenedParam(href: string): string {
  const url = new URL(href);
  url.searchParams.delete(OPENED_PARAM);
  return `${url.pathname}${url.search}${url.hash}`;
}
