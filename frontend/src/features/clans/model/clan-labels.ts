import type {
  ClanCardData,
  ClanDetails,
  ClanFocus,
  ClanPerson,
  ClanRole,
  JoinPolicy,
  RoleTitles,
} from "./clan";

export const FOCUS_LABELS: Record<ClanFocus, string> = {
  art: "Art",
  cosplay: "Cosplay",
  theory: "Theory",
  watch_along: "Watch-along",
  general: "General",
};
export const CLAN_FOCUSES = Object.keys(FOCUS_LABELS) as ClanFocus[];

export const JOIN_POLICY_LABELS: Record<JoinPolicy, string> = {
  open: "Open to join",
  approval: "By application",
  invite: "Invite only",
};
export const JOIN_POLICIES = Object.keys(JOIN_POLICY_LABELS) as JoinPolicy[];

/** Highest first, as the server orders members. */
export const CLAN_ROLES = ["leader", "co_leader", "officer", "member"] as const satisfies ClanRole[];

export const ROLE_LABELS: Record<ClanRole, string> = {
  leader: "Leader",
  co_leader: "Co-leader",
  officer: "Officer",
  member: "Member",
};

/** What this clan calls a role: its own title, or the standard name. */
export function roleTitle(role: ClanRole, titles: RoleTitles): string {
  return titles[role]?.trim() || ROLE_LABELS[role];
}

export function memberCountLabel(clan: { member_count: number; max_members: number }): string {
  return `${clan.member_count} / ${clan.max_members} members`;
}

/** The clan's place in this season's wars, or null while it has none. */
export function seasonLabel(
  clan: Pick<ClanCardData, "season_rank" | "season_vp">,
): string | null {
  return !clan.season_rank ? null : `#${clan.season_rank} · ${clan.season_vp ?? 0} VP`;
}

const AWARDS = ["Champion", "Second place", "Third place"];

export function awardLabel({ season, rank }: ClanDetails["awards"][number]): string {
  return `${AWARDS[rank - 1] ?? `Place ${rank}`}, season ${season}`;
}

export function displayName(person: ClanPerson): string {
  return person.display_name || person.username;
}

const DATE = new Intl.DateTimeFormat("en", { dateStyle: "medium" });

export function clanDate(iso: string): string {
  return DATE.format(new Date(iso));
}
