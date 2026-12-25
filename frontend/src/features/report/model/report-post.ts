import { z } from "zod";
import { ApiRequestError } from "@/lib/api/errors";
import type { ReportPayload, ReportReason } from "../api/report-api";

export const NOTE_MAX_LENGTH = 500;
const SOURCE_URL_MAX_LENGTH = 500;

const REASON_LABELS: Record<ReportReason, string> = {
  stolen_art: "Stolen art",
  undisclosed_ai: "AI art that isn’t labelled",
  nsfw: "Sexual or explicit content",
  politics_religion: "Politics or religion",
  harassment: "Harassment",
  spam: "Spam",
  other: "Something else",
};

export const REPORT_REASONS = Object.entries(REASON_LABELS) as [ReportReason, string][];

export function needsSourceUrl(reason: ReportReason | undefined): boolean {
  return reason === "stolen_art";
}

function isWebUrl(value: string): boolean {
  if (!URL.canParse(value)) return false;
  return ["http:", "https:"].includes(new URL(value).protocol);
}

const SOURCE_REQUIRED = "Add a link to the original artwork.";
const SOURCE_INVALID = "Enter a full public link, starting with https://.";

/** Mirrors the server's rules (backend moderation/report_services.py), which re-checks them all. */
export const reportSchema = z
  .object({
    reason: z.enum(Object.keys(REASON_LABELS) as [ReportReason, ...ReportReason[]], {
      error: "Choose a reason.",
    }),
    sourceUrl: z.string().trim(),
    note: z.string().trim().max(NOTE_MAX_LENGTH, `Keep the note to ${NOTE_MAX_LENGTH} characters.`),
  })
  .superRefine(({ reason, sourceUrl }, context) => {
    // The field is hidden for other reasons, so whatever is left in it must not block them.
    if (!needsSourceUrl(reason)) return;
    const problem = !sourceUrl
      ? SOURCE_REQUIRED
      : sourceUrl.length > SOURCE_URL_MAX_LENGTH || !isWebUrl(sourceUrl)
        ? SOURCE_INVALID
        : null;
    if (problem) context.addIssue({ code: "custom", path: ["sourceUrl"], message: problem });
  });

/** What the form holds; no reason is chosen at first. */
export type ReportFormValues = z.input<typeof reportSchema>;
export type ReportValues = z.output<typeof reportSchema>;

export function toReportPayload(postId: string, values: ReportValues): ReportPayload {
  return {
    post_id: postId,
    reason: values.reason,
    source_url: needsSourceUrl(values.reason) ? values.sourceUrl : "",
    note: values.note,
  };
}

export interface ReportFailure {
  /** The field the message belongs to; "root" when it isn't about one. */
  field: "reason" | "sourceUrl" | "note" | "root";
  message: string;
}

const FAILURES: Record<string, ReportFailure> = {
  already_reported: {
    field: "reason",
    message: "You already reported this post for this reason. Our team will review it.",
  },
  too_many_reports: {
    field: "root",
    message: "You’ve reached today’s report limit. Try again tomorrow.",
  },
  source_url_required: { field: "sourceUrl", message: SOURCE_REQUIRED },
  invalid_source_url: {
    field: "sourceUrl",
    message: "That link can’t be used. Enter a public link to the original outside SenkaiHub.",
  },
  not_found: { field: "root", message: "This post is no longer available." },
};

/** Turns a failed report into the message to show and where to show it. */
export function reportFailure(error: unknown): ReportFailure {
  if (error instanceof ApiRequestError && error.body) {
    return FAILURES[error.body.code] ?? { field: "root", message: error.body.message };
  }
  return { field: "root", message: "Your report wasn’t sent. Check your connection and try again." };
}

/** Reporting needs an account, and nobody can report their own post. */
export function canReportPost(viewerUsername: string | null | undefined, authorUsername: string): boolean {
  return Boolean(viewerUsername) && viewerUsername !== authorUsername;
}
