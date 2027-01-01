import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type {
  Ballot,
  BallotSide,
  ClanWarPage,
  War,
  WarEntry,
  WarEntryInput,
  WarFront,
  WarLeaderboard,
  WarResults,
} from "../model/war";

async function fetchCurrentWar(): Promise<War | null> {
  const { data, error, response } = await apiClient.GET("/api/wars/current");
  if (!error) return data;
  const failure = new ApiRequestError(response.status, error);
  if (failure.body?.code === "no_current_war") return null;
  throw failure;
}

/** This week's war and the schedule, asked for together so that they always match. */
export async function fetchWarFront(): Promise<WarFront> {
  const [war, schedule] = await Promise.all([
    fetchCurrentWar(),
    apiClient.GET("/api/wars/schedule"),
  ]);
  if (schedule.error) throw new ApiRequestError(schedule.response.status, schedule.error);
  return { war, schedule: schedule.data };
}

export async function fetchWarResults(warId: number): Promise<WarResults> {
  const { data, error, response } = await apiClient.GET("/api/wars/{war_id}/results", {
    params: { path: { war_id: warId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Without a season, the newest one. */
export async function fetchLeaderboard(season: number | null): Promise<WarLeaderboard> {
  const { data, error, response } = await apiClient.GET("/api/wars/leaderboard", {
    params: { query: { season: season ?? undefined } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function fetchClanWars(slug: string, cursor: string | null): Promise<ClanWarPage> {
  const { data, error, response } = await apiClient.GET("/api/clans/{slug}/wars", {
    params: { path: { slug }, query: { cursor: cursor ?? undefined } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function registerClan(): Promise<void> {
  const { error, response } = await apiClient.POST("/api/wars/current/registration");
  if (error) throw new ApiRequestError(response.status, error);
}

export async function withdrawClan(): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/wars/current/registration");
  if (error) throw new ApiRequestError(response.status, error);
}

export async function fetchWarEntries(): Promise<WarEntry[]> {
  const { data, error, response } = await apiClient.GET("/api/wars/current/entries");
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function enterWar(entry: WarEntryInput): Promise<void> {
  const { error, response } = await apiClient.POST("/api/wars/current/entries", { body: entry });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function withdrawEntry(): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/wars/current/entries/mine");
  if (error) throw new ApiRequestError(response.status, error);
}

export async function saveLineup(entryIds: number[]): Promise<void> {
  const { error, response } = await apiClient.PUT("/api/wars/current/lineup", {
    body: { entry_ids: entryIds },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

/** The next duel to judge, without the ones in `skip`. */
export async function fetchBallot(skip: string[]): Promise<Ballot> {
  const { data, error, response } = await apiClient.GET("/api/wars/current/ballot", {
    params: { query: { skip: skip.join(",") } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function castVote(duelId: string, choice: BallotSide): Promise<void> {
  const { error, response } = await apiClient.POST("/api/wars/duels/{duel_id}/vote", {
    params: { path: { duel_id: duelId } },
    body: { choice },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
