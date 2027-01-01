"use client";

import { useMutation } from "@tanstack/react-query";
import { createClanReport } from "../api/report-api";
import type { ClanReportValues } from "../model/report-clan";

export function useReportClan(clanSlug: string) {
  return useMutation({
    mutationFn: (values: ClanReportValues) => createClanReport({ clan_slug: clanSlug, ...values }),
  });
}
