import type { ClanDetails } from "./clan";

/** What the membership button offers. */
export type JoinState =
  | "member"
  | "sign_in"
  | "pending"
  | "in_other_clan"
  | "full"
  | "invite_only"
  | "apply"
  | "join";

export function joinState(
  clan: Pick<ClanDetails, "viewer" | "join_policy" | "member_count" | "max_members">,
  visitor: { isSignedIn: boolean; hasClan: boolean },
): JoinState {
  if (clan.viewer.role) return "member";
  if (!visitor.isSignedIn) return "sign_in";
  // Before the checks below: an application can still be withdrawn from a clan that filled up.
  if (clan.viewer.has_pending_application) return "pending";
  if (visitor.hasClan) return "in_other_clan";
  if (clan.member_count >= clan.max_members) return "full";
  if (clan.join_policy === "invite") return "invite_only";
  return clan.join_policy === "approval" ? "apply" : "join";
}
