"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchSeriesDetail } from "../api/tracker-api";

export function useSeriesDetail(seriesId: number) {
  return useQuery({
    queryKey: ["tracker", "series", "detail", seriesId],
    queryFn: ({ signal }) => fetchSeriesDetail(seriesId, signal),
    enabled: Number.isFinite(seriesId) && seriesId > 0,
  });
}
