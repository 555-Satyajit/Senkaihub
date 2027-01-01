import { ApiRequestError } from "@/lib/api/errors";

/**
 * Messages for the codes the clan endpoints answer with. Codes missing here (the ones about one
 * input, such as `invalid_name`) keep the server's own message, which names the exact limit.
 */
const MESSAGES: Record<string, string> = {
  FEATURE_DISABLED: "Clans are switched off right now. Try again later.",
  not_authenticated: "Your session ended. Sign in and try again.",
  onboarding_required: "Finish setting up your account first.",
  clan_not_found: "This clan no longer exists.",
  clan_suspended: "This clan is suspended, so nothing in it can change.",
  clan_full: "This clan is full.",
  invite_only: "This clan is invite only.",
  banned_from_clan: "You can't join this clan.",
  already_in_clan: "They're already in a clan.",
  already_applied: "You've already applied to this clan.",
  already_banned: "They're already banned from this clan.",
  application_closed: "Someone already answered this application, or it was withdrawn.",
  application_not_found: "That application is no longer open.",
  member_not_found: "They're no longer on this list.",
  not_a_member: "You're no longer a member of this clan.",
  insufficient_role: "Your role in this clan doesn't allow that any more.",
  role_full: "Every place for that role is taken.",
  leader_must_transfer: "Hand the clan to someone else before you leave.",
  post_not_found: "That post is no longer in this clan.",
  too_many_pins: "A clan can pin three posts. Unpin one first.",
  not_your_invite: "This invite is for somebody else.",
  invite_not_found: "This invite no longer exists.",
  invite_expired: "This invite expired, was used up or was withdrawn.",
  already_invited: "They already have an open invite.",
  reinvite_too_soon: "They turned down an invite recently. Wait a week before inviting them again.",
  too_many_invites: "There are too many open invites. Revoke one first.",
  vault_not_found: "This vault was archived, or you can't open it.",
  vault_exists: "Your clan already has a vault for this series.",
  series_not_found: "That series isn't in the catalogue any more.",
  room_not_found: "This room was closed, or your role doesn't open it any more.",
  message_not_found: "That message is no longer there.",
  room_exists: "The clan already has a room with this name.",
  main_room: "The main room stays open to everyone in the clan.",
  muted: "You're muted in this clan's chat right now.",
  slow_down: "You're sending messages too quickly. Wait a few seconds.",
  client_id_used: "This message couldn't be sent. Write it again.",
  already_reported: "You've already reported this message.",
  too_many_reports: "You've reported a lot today. Try again tomorrow.",
  cannot_target_self: "You can't do that to yourself.",
};

export const UNKNOWN_CLAN_ERROR = "Something went wrong. Please try again.";

export function clanErrorCode(error: unknown): string | null {
  return error instanceof ApiRequestError ? (error.body?.code ?? null) : null;
}

/** What to tell the person. `overrides` reword a code for one place, e.g. a dialog about yourself. */
export function clanErrorMessage(error: unknown, overrides: Record<string, string> = {}): string {
  const code = clanErrorCode(error);
  if (!code) return UNKNOWN_CLAN_ERROR;
  const known = overrides[code] ?? MESSAGES[code];
  if (known) return known;
  return (error instanceof ApiRequestError && error.body?.message) || UNKNOWN_CLAN_ERROR;
}

/** The page showed something that is no longer true: somebody else acted first. */
export function isOutdatedClanError(error: unknown): boolean {
  return error instanceof ApiRequestError && [403, 404, 409, 410].includes(error.status);
}
