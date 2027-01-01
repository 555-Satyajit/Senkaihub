/**
 * This browser's push subscription, and who turned it on. Outside the features, because signing
 * out (auth) needs it as much as the notifications do.
 */

const WORKER_URL = "/sw.js";
// A subscription outlives a session, so without this the next person who signs in on a shared
// browser would seem to have turned it on.
const OWNER_KEY = "senkaihub:push-owner";

export interface PushKeys {
  endpoint: string;
  p256dh: string;
  auth: string;
}

export function isPushSupported(): boolean {
  return (
    window.isSecureContext &&
    "serviceWorker" in navigator &&
    "PushManager" in window &&
    "Notification" in window
  );
}

/** Opened from the home screen or the dock, without the browser's own bars. */
export function isInstalledApp(): boolean {
  return window.matchMedia("(display-mode: standalone)").matches;
}

/** The subscription in this browser, if this person turned it on with the server's current key. */
export async function ownSubscription(
  userId: number,
  publicKey: string,
): Promise<PushSubscription | null> {
  const subscription = await currentSubscription();
  return subscription && readOwner() === String(userId) && hasKey(subscription, publicKey)
    ? subscription
    : null;
}

/** Ends a subscription that somebody else left in this browser. */
export async function dropOthersSubscription(userId: number): Promise<void> {
  if (readOwner() === String(userId)) return;
  await (await currentSubscription())?.unsubscribe();
}

/** Nobody is signed in any more, for example because the session expired. */
export async function dropSubscriptionAfterSession(): Promise<void> {
  if (readOwner() !== null) await unsubscribeThisBrowser();
}

/** Needs the permission already. Replaces a subscription that isn't this person's. */
export async function subscribeThisBrowser(
  userId: number,
  publicKey: string,
): Promise<PushSubscription> {
  await navigator.serviceWorker.register(WORKER_URL, { scope: "/", updateViaCache: "none" });
  const own = await ownSubscription(userId, publicKey);
  if (own) return own;
  await (await currentSubscription())?.unsubscribe();
  const registration = await navigator.serviceWorker.ready;
  const subscription = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: publicKey,
  });
  writeOwner(String(userId));
  return subscription;
}

/** Forgets who turned it on at once, so that even if the rest fails nothing is saved again. */
export async function unsubscribeThisBrowser(): Promise<void> {
  writeOwner(null);
  await (await currentSubscription())?.unsubscribe();
}

export function pushKeys(subscription: PushSubscription): PushKeys {
  const { endpoint, keys } = subscription.toJSON();
  return { endpoint: endpoint ?? "", p256dh: keys?.p256dh ?? "", auth: keys?.auth ?? "" };
}

async function currentSubscription(): Promise<PushSubscription | null> {
  if (!isPushSupported()) return null;
  const registration = await navigator.serviceWorker.getRegistration("/");
  return (await registration?.pushManager.getSubscription()) ?? null;
}

function hasKey(subscription: PushSubscription, publicKey: string): boolean {
  const key = subscription.options?.applicationServerKey;
  if (!key) return true; // the browser doesn't say
  const text = btoa(String.fromCharCode(...new Uint8Array(key)));
  return text.replaceAll("+", "-").replaceAll("/", "_").replace(/=+$/, "") === publicKey;
}

// Storage can be switched off. Nobody is the owner then, and push stays off.
function readOwner(): string | null {
  try {
    return localStorage.getItem(OWNER_KEY);
  } catch {
    return null;
  }
}

function writeOwner(owner: string | null): void {
  try {
    if (owner === null) localStorage.removeItem(OWNER_KEY);
    else localStorage.setItem(OWNER_KEY, owner);
  } catch {
    // See readOwner.
  }
}
