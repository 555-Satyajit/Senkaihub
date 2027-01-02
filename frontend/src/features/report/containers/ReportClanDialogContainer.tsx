"use client";

import { createClanReport } from "../api/report-api";
import { CLAN_REPORT_REASONS } from "../model/report-simple";
import { ReportSimpleDialogContainer, type ReportDialogState } from "./ReportSimpleDialogContainer";

export function ReportClanDialogContainer({
  clanSlug,
  ...dialog
}: ReportDialogState & { clanSlug: string }) {
  return (
    <ReportSimpleDialogContainer
      {...dialog}
      subject="clan"
      description="Tell us what’s wrong. The clan won’t know who reported it."
      reasons={CLAN_REPORT_REASONS}
      send={(values) => createClanReport({ clan_slug: clanSlug, ...values })}
    />
  );
}
