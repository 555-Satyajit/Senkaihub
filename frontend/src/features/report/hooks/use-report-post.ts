"use client";

import { useMutation } from "@tanstack/react-query";
import { createReport } from "../api/report-api";
import { toReportPayload, type ReportValues } from "../model/report-post";

export function useReportPost(postId: string) {
  return useMutation({
    mutationFn: (values: ReportValues) => createReport(toReportPayload(postId, values)),
  });
}
