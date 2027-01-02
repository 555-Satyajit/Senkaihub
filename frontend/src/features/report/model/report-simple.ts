import { z } from "zod";
import { ApiRequestError } from "@/lib/api/errors";
import type {
  ClanReportReason,
  CommentReportReason,
  PersonReportReason,
} from "../api/report-api";
import { reportNote } from "./report-note";

/** Reports that are a reason and a note. Posts also ask for a link (report-post.ts). */
export type SimpleReportValues<Reason extends string> = { reason: Reason; note: string };

export const simpleReportSchema = z.object({
  reason: z.string().min(1, "Choose a reason."),
  note: reportNote,
});
export type SimpleReportFormValues = z.input<typeof simpleReportSchema>;

const list = <Reason extends string>(labels: Record<Reason, string>) =>
  Object.entries(labels) as [Reason, string][];

export const CLAN_REPORT_REASONS = list<ClanReportReason>({
  offensive: "Offensive name, image or text",
  impersonation: "Pretends to be someone else",
  politics_religion: "Politics or religion",
  harassment: "Harassment",
  spam: "Spam",
  other: "Something else",
});

/** The same as for clans: both have a name, pictures and a text. */
export const PERSON_REPORT_REASONS: [PersonReportReason, string][] = CLAN_REPORT_REASONS;

export const COMMENT_REPORT_REASONS = list<CommentReportReason>({
  harassment: "Harassment",
  offensive: "Offensive",
  politics_religion: "Politics or religion",
  spam: "Spam",
  other: "Something else",
});

/** The message for a report that wasn't accepted. `subject` is "clan", "person" or "comment". */
export function simpleReportFailure(error: unknown, subject: string): string {
  if (!(error instanceof ApiRequestError && error.body)) {
    return "Your report wasn’t sent. Check your connection and try again.";
  }
  switch (error.body.code) {
    case "already_reported":
      return `You already reported this ${subject}. Our team will review it.`;
    case "too_many_reports":
      return "You’ve reached today’s report limit. Try again tomorrow.";
    case "clan_not_found":
    case "comment_not_found":
    case "not_found":
      return `This ${subject} is no longer available.`;
    default:
      return error.body.message;
  }
}
