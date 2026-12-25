import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type {
  ApexCategory,
  ApexGalleryPage,
  ApexLane,
  ApexPeriodType,
  HallOfFamePage,
  HofPeriodPage,
} from "../model/apex-types";
import {
  mapApexGallery,
  mapGalleryCategories,
  mapHallOfFame,
  mapHofPeriods,
} from "./apex-mappers";

export interface ApexGalleryParams {
  /** A gallery category's slug, or "all". */
  category?: string;
  lane?: ApexLane;
  cursor?: string | null;
  limit?: number;
}

export async function fetchApexGallery({
  category = "all",
  lane = "trending",
  cursor,
  limit = 20,
}: ApexGalleryParams = {}): Promise<ApexGalleryPage> {
  const { data, error, response } = await apiClient.GET("/api/posts/apex/gallery", {
    params: { query: { category, lane, cursor: cursor ?? undefined, limit } },
  });
  if (!data) throw new ApiRequestError(response.status, error);
  return mapApexGallery(data);
}

export interface HallOfFameParams {
  periodType?: ApexPeriodType;
  /** Defaults to the latest closed period. */
  periodKey?: string;
  /** A category's slug, or "all". */
  scope?: string;
}

export async function fetchHallOfFame({
  periodType = "weekly",
  periodKey,
  scope = "all",
}: HallOfFameParams = {}): Promise<HallOfFamePage> {
  const { data, error, response } = await apiClient.GET("/api/posts/apex/hall-of-fame", {
    params: { query: { period_type: periodType, period_key: periodKey, scope } },
  });
  if (!data) throw new ApiRequestError(response.status, error);
  return mapHallOfFame(data);
}

export interface HofPeriodsParams {
  periodType: ApexPeriodType;
  scope?: string;
  cursor?: string | null;
  limit?: number;
}

export async function fetchHofPeriods({
  periodType,
  scope = "all",
  cursor,
  limit = 20,
}: HofPeriodsParams): Promise<HofPeriodPage> {
  const { data, error, response } = await apiClient.GET("/api/posts/apex/hall-of-fame/periods", {
    params: { query: { period_type: periodType, scope, cursor: cursor ?? undefined, limit } },
  });
  if (!data) throw new ApiRequestError(response.status, error);
  return mapHofPeriods(data);
}

export async function fetchGalleryCategories(): Promise<ApexCategory[]> {
  const { data, error, response } = await apiClient.GET("/api/posts/categories");
  if (!data) throw new ApiRequestError(response.status, error);
  return mapGalleryCategories(data);
}
