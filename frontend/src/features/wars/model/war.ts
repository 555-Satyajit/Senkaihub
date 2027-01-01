import type { components } from "@/lib/api/schema";

type Schemas = components["schemas"];

export type War = Schemas["WarOut"];
export type WarSchedule = Schemas["WarScheduleOut"];
export type WarMatch = Schemas["WarMatchOut"];
export type WarClan = Schemas["ClanMiniOut"];
export type WarEntry = Schemas["WarEntryOut"];
export type WarEntryInput = Schemas["WarEntryIn"];
export type WarResults = Schemas["WarResultsOut"];
export type WarResultMatch = Schemas["WarResultMatchOut"];
export type WarResultEntry = Schemas["WarResultEntryOut"];
export type WarDuel = Schemas["WarDuelOut"];
export type WarLeaderboard = Schemas["WarLeaderboardOut"];
export type WarStanding = Schemas["WarStandingOut"];
export type ClanWarPage = Schemas["ClanWarPageOut"];
export type ClanWarItem = Schemas["ClanWarOut"];
export type Ballot = Schemas["BallotOut"];
export type BallotDuel = Schemas["BallotDuelOut"];
export type BallotSide = Schemas["VoteIn"]["choice"];

/** The war of this week, if there is one, and when the next one opens. */
export interface WarFront {
  war: War | null;
  schedule: WarSchedule;
}
