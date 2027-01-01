import { unitLabel, unitName, type SeriesKind } from "@/features/tracker";
import type { LockedPosts } from "./clan";

const posts = (count: number) => `${count} post${count === 1 ? "" : "s"}`;

export const vaultHref = (slug: string, vaultId: number) => `/clan/${slug}/vaults/${vaultId}`;

export const postInVaultHref = (slug: string, vaultId: number) =>
  `/create-post?clan=${encodeURIComponent(slug)}&vault=${vaultId}`;

/** "Episode 12: 4 posts" */
export const lockedGroupLabel = (kind: SeriesKind, group: LockedPosts) =>
  `${unitLabel(kind, group.unlock_unit)}: ${posts(group.count)}`;

/** "Episode 5 of 12". Without progress there is nothing to count yet. */
export function progressLabel(kind: SeriesKind, unit: number, total: number | null): string {
  if (unit === 0) return "Not started";
  return total ? `${unitLabel(kind, unit)} of ${total}` : unitLabel(kind, unit);
}

/** How many of the locked posts open at this episode or chapter. */
export const unlockCount = (locked: LockedPosts[], unit: number) =>
  locked.reduce((sum, group) => (group.unlock_unit <= unit ? sum + group.count : sum), 0);

/**
 * Whether to ask before saving. Going up asks when it opens posts, and also while it isn't known
 * what is locked. Going down never shows anything new.
 */
export function needsUnlockConfirmation(
  locked: LockedPosts[] | undefined,
  from: number,
  to: number,
): boolean {
  if (to <= from) return false;
  return locked === undefined || unlockCount(locked, to) > 0;
}

/** What the question says: "This unlocks posts up to episode 12." */
export function unlockQuestion(
  kind: SeriesKind,
  locked: LockedPosts[] | undefined,
  unit: number,
): string {
  const upTo = `up to ${unitName(kind)} ${unit}`;
  return locked
    ? `This unlocks posts ${upTo}. ${posts(unlockCount(locked, unit))} will open.`
    : `This unlocks posts ${upTo}.`;
}

/** Said, and read out, once the new progress is saved. */
export function progressSavedText(
  kind: SeriesKind,
  locked: LockedPosts[] | undefined,
  from: number,
  to: number,
): string {
  if (to < from) {
    return to === 0
      ? "Progress reset. Other people’s posts are locked again."
      : `Posts after ${unitName(kind)} ${to} are locked again.`;
  }
  const count = unlockCount(locked ?? [], to);
  return count > 0
    ? `${posts(count)} unlocked, up to ${unitName(kind)} ${to}.`
    : `Progress saved: ${unitName(kind)} ${to}.`;
}

/** What was on the page before progress went up, to tell which posts are new to it. */
export interface Reveal {
  fromUnit: number;
  shownIds: ReadonlySet<string>;
}

/** Own posts were open before, and older ones may only now be scrolled into the list. */
export const isNewlyUnlocked = (
  post: { id: string; unlockUnit?: number | null },
  reveal: Reveal | null,
) =>
  reveal !== null && (post.unlockUnit ?? 0) > reveal.fromUnit && !reveal.shownIds.has(post.id);
