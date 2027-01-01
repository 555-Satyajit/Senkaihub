import { z } from "zod";
import { ApiRequestError } from "@/lib/api/errors";
import type { ClanReportReason } from "../api/report-api";
import { reportNote } from "./report-note";

const REASON_LABELS: Record<ClanReportReason, string> = {
  offensive: "Offensive name, image or text",
  impersonation: "Pretends to be someone else",
  politics_religion: "Politics or religion",
  harassment: "Harassment",
  spam: "Spam",
  other: "Something else",
};

export const CLAN_REPORT_REASONS = Object.entries(REASON_LABELS) as [ClanReportReason, string][];

export const clanReportSchema = z.object({
  reason: z.enum(Object.keys(REASON_LABELS) as [ClanReportReason, ...ClanReportReason[]], {
    error: "Choose a reason.",
  }),
  note: reportNote,
});

export type ClanReportFormValues = z.input<typeof clanReportSchema>;
export type ClanReportValues = z.output<typeof clanReportSchema>;

const FAILURES: Record<string, string> = {
  already_reported: "You already reported this clan. Our team will review it.",
  too_many_reports: "You’ve reached today’s report limit. Try again tomorrow.",
  clan_not_found: "This clan is no longer available.",
};

export function clanReportFailure(error: unknown): string {
  if (error instanceof ApiRequestError && error.body) {
    return FAILURES[error.body.code] ?? error.body.message;
  }
  return "Your report wasn’t sent. Check your connection and try again.";
}
