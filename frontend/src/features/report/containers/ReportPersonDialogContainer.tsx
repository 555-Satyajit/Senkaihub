"use client";

import { createPersonReport } from "../api/report-api";
import { PERSON_REPORT_REASONS } from "../model/report-simple";
import { ReportSimpleDialogContainer, type ReportDialogState } from "./ReportSimpleDialogContainer";

export function ReportPersonDialogContainer({
  username,
  ...dialog
}: ReportDialogState & { username: string }) {
  return (
    <ReportSimpleDialogContainer
      {...dialog}
      subject="person"
      description="Tell us what’s wrong. They won’t know who reported them."
      reasons={PERSON_REPORT_REASONS}
      send={(values) => createPersonReport({ username, ...values })}
    />
  );
}
