import type { ClanInvitePreview, ClanMini } from "./clan";

export type InviteState =
  | "loading"
  | "expired"
  /** Signed out: joining needs an account, and a personal invite can't be checked yet. */
  | "sign_in"
  | "not_yours"
  | "member"
  /** In another clan, which they have to leave first. */
  | "other_clan"
  | "can_join";

/** What somebody who opened an invite can do with it. */
export function inviteState(
  invite: ClanInvitePreview,
  viewer: { isSignedIn: boolean; isKnown: boolean; clan: Pick<ClanMini, "slug"> | null },
): InviteState {
  if (viewer.clan?.slug === invite.clan.slug) return "member";
  if (!invite.valid) return "expired";
  if (viewer.isSignedIn && invite.for_you === false) return "not_yours";
  if (!viewer.isKnown) return "loading";
  if (!viewer.isSignedIn) return "sign_in";
  return viewer.clan ? "other_clan" : "can_join";
}

/** The link to send to somebody. */
export function inviteUrl(origin: string, code: string): string {
  return `${origin}/invite/${encodeURIComponent(code)}`;
}
