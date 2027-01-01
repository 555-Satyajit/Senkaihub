import type { components } from "@/lib/api/schema";
import { ApiRequestError } from "@/lib/api/errors";
import type { SeriesKind } from "./series";

type Schemas = components["schemas"];

export type ListRead = Schemas["ListReadOut"];
export type ListMatch = Schemas["ListMatchOut"];
export type ListUnmatched = Schemas["ListUnmatchedOut"];
export type ImportResult = Schemas["ListImportOut"];

/** Which columns hold what, and what rows are that don't say so. */
export interface ListOptions {
  title: number | null;
  unit: number | null;
  kind: number | null;
  defaultKind: SeriesKind;
}

export const INITIAL_OPTIONS: ListOptions = {
  title: null,
  unit: null,
  kind: null,
  defaultKind: "anime",
};

/** Nothing can be matched before both are known. */
export const hasColumns = ({ title, unit }: Pick<ListOptions, "title" | "unit">) =>
  title !== null && unit !== null;

const REASONS: Record<ListUnmatched["reason"], string> = {
  not_found: "not in our catalogue under this title",
  several_series: "more than one series has this title",
  repeated: "in your list more than once, with different progress",
  unclear_progress: "the progress isn’t a plain number",
};

export const unmatchedText = ({ title, reason }: ListUnmatched) =>
  `${title || "No title"}: ${REASONS[reason]}`;

/** What the import is sent: only the matches that were ticked. */
export const pickedEntries = (matches: ListMatch[], picked: ReadonlySet<number>) =>
  matches
    .filter(({ series }) => picked.has(series.id))
    .map(({ series, unit }) => ({ series_id: series.id, unit }));

/** "42 series will be updated. This unlocks 7 posts." */
export function importSummary({ updated, unlocks }: ImportResult): string {
  if (updated === 0) return "Nothing will change: your progress is already this far.";
  const unlocked =
    unlocks === 0 ? "No vault posts unlock." : `This unlocks ${unlocks} post${unlocks === 1 ? "" : "s"}.`;
  return `${updated} series will be updated. ${unlocked}`;
}

export const importedText = ({ updated, unlocks }: ImportResult) =>
  `${updated} series updated${unlocks > 0 ? `, ${unlocks} post${unlocks === 1 ? "" : "s"} unlocked` : ""}.`;

/** The API's messages for these endpoints are written for the person importing. */
export const importErrorText = (error: unknown) =>
  (error instanceof ApiRequestError && error.status < 500 && error.body?.message) ||
  "Something went wrong. Please try again.";
