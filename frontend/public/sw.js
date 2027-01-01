/*
 * The service worker: shows pushes as popups and opens what they are about. It caches nothing.
 * Served as it is, so it can't import anything. The payload comes from the backend's
 * apps/notifications/push_delivery.py: { id, title, body, url, tag }.
 */

const FALLBACK = { title: "SenkaiHub", body: "You have a new notification." };
const ICON = "/icons/icon-192.png";
// The page reads this from the address and marks the notification as read.
const OPENED_PARAM = "notification";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

// Every push shows a popup, whatever is in it: Safari takes the permission away otherwise.
self.addEventListener("push", (event) => {
  const { title, body, url, tag, id } = readPayload(event.data);
  const options = { body, icon: ICON, data: { url, id } };
  // One with the same tag is replaced. Without renotify that would happen silently.
  if (tag) Object.assign(options, { tag, renotify: true });
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(open(targetOf(event.notification.data)));
});

function readPayload(data) {
  try {
    const { title, body, url, tag, id } = data.json();
    if (typeof title !== "string" || !title) return FALLBACK;
    return {
      title,
      body: typeof body === "string" ? body : "",
      url: typeof url === "string" ? url : null,
      tag: typeof tag === "string" ? tag : "",
      id: Number.isSafeInteger(id) ? id : null,
    };
  } catch {
    return FALLBACK;
  }
}

/** Always a page of this site. The list, when there is no other. */
function targetOf(data) {
  const { origin } = self.location;
  const list = new URL("/notifications", origin);
  let target = list;
  try {
    if (data?.url) target = new URL(data.url, origin);
  } catch {
    // Not an address.
  }
  if (target.origin !== origin) target = list;
  if (data?.id) target.searchParams.set(OPENED_PARAM, String(data.id));
  return target;
}

async function open(target) {
  const tabs = await self.clients.matchAll({ type: "window" });
  // Not one where a post is being written: that would be lost.
  const usable = tabs.filter((tab) => !new URL(tab.url).pathname.startsWith("/create-post"));
  const tab =
    usable.find((each) => new URL(each.url).pathname === target.pathname) ??
    usable.find((each) => each.visibilityState === "visible") ??
    usable[0];
  if (tab) {
    try {
      await (await tab.focus()).navigate(target.href);
      return;
    } catch {
      // It was closed meanwhile.
    }
  }
  await self.clients.openWindow(target.href);
}
