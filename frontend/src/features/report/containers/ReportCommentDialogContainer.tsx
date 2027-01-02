"use client";

import { createCommentReport } from "../api/report-api";
import { COMMENT_REPORT_REASONS } from "../model/report-simple";
import { ReportSimpleDialogContainer, type ReportDialogState } from "./ReportSimpleDialogContainer";

export function ReportCommentDialogContainer({
  commentId,
  ...dialog
}: ReportDialogState & { commentId: number }) {
  return (
    <ReportSimpleDialogContainer
      {...dialog}
      subject="comment"
      description="Tell us what’s wrong. The author won’t know who reported it."
      reasons={COMMENT_REPORT_REASONS}
      send={(values) => createCommentReport({ comment_id: commentId, ...values })}
    />
  );
}
