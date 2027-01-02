import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";

export type ReportReason = components["schemas"]["Reason"];
export type ReportPayload = components["schemas"]["ReportIn"];

export async function createReport(payload: ReportPayload): Promise<void> {
  const { error, response } = await apiClient.POST("/api/moderation/reports", { body: payload });
  if (error) throw new ApiRequestError(response.status, error);
}

export type PersonReportPayload = components["schemas"]["PersonReportIn"];
export type PersonReportReason = PersonReportPayload["reason"];

export async function createPersonReport(payload: PersonReportPayload): Promise<void> {
  const { error, response } = await apiClient.POST("/api/moderation/person-reports", {
    body: payload,
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export type CommentReportPayload = components["schemas"]["CommentReportIn"];
export type CommentReportReason = CommentReportPayload["reason"];

export async function createCommentReport(payload: CommentReportPayload): Promise<void> {
  const { error, response } = await apiClient.POST("/api/moderation/comment-reports", {
    body: payload,
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export type ClanReportPayload = components["schemas"]["ClanReportIn"];
export type ClanReportReason = ClanReportPayload["reason"];

export async function createClanReport(payload: ClanReportPayload): Promise<void> {
  const { error, response } = await apiClient.POST("/api/moderation/clan-reports", {
    body: payload,
  });
  if (error) throw new ApiRequestError(response.status, error);
}
