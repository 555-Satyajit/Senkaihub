import { clanErrorMessage } from "@/features/clans";

/** Other codes keep the server's own message, which was written for the person reading it. */
const MESSAGES: Record<string, string> = {
  FEATURE_DISABLED: "Clan wars are switched off right now. Try again later.",
  insufficient_role: "Only the leader and co-leaders can do that.",
  clan_not_found: "This clan no longer exists.",
};

export function warErrorMessage(error: unknown): string {
  return clanErrorMessage(error, MESSAGES);
}

export { MESSAGES as WAR_ERROR_OVERRIDES };
