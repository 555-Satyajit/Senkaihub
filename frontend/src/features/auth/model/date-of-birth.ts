import { z } from "zod";

/** What the three selects hold: numbers without leading zeros, or "" before a choice. */
export interface DateParts {
  month: string;
  day: string;
  year: string;
}

export const NO_DATE: DateParts = { month: "", day: "", year: "" };

const YEARS_BACK = 120; // as far as the server accepts
const LEAP_YEAR = 2000;

const option = (value: number, label = String(value)) => ({ value: String(value), label });
const range = (from: number, length: number) => Array.from({ length }, (_, index) => from + index);

const monthName = new Intl.DateTimeFormat("en", { month: "long", timeZone: "UTC" });
export const MONTH_OPTIONS = range(1, 12).map((month) =>
  option(month, monthName.format(Date.UTC(LEAP_YEAR, month - 1))),
);

export const yearOptions = (thisYear: number) =>
  range(0, YEARS_BACK + 1).map((ago) => option(thisYear - ago));

/** 31 until a month is chosen, and 29 for February until a year is. */
function daysInMonth({ month, year }: DateParts): number {
  if (!month) return 31;
  return new Date(Date.UTC(Number(year) || LEAP_YEAR, Number(month), 0)).getUTCDate();
}

export const dayOptions = (parts: DateParts) =>
  range(1, daysInMonth(parts)).map((day) => option(day));

/** The date with one part changed, without a day that the new month doesn't have. */
export function withPart(parts: DateParts, change: Partial<DateParts>): DateParts {
  const next = { ...parts, ...change };
  return Number(next.day) > daysInMonth(next) ? { ...next, day: "" } : next;
}

/** As the API takes it: 2011-01-02. */
export function toIsoDate({ year, month, day }: DateParts): string {
  return [year.padStart(4, "0"), month.padStart(2, "0"), day.padStart(2, "0")].join("-");
}

/** Only complete or not. Which dates are allowed is for the server to say, and never a hint here. */
export const dateOfBirthSchema = z
  .object({ month: z.string(), day: z.string(), year: z.string() })
  .refine(({ month, day, year }) => month && day && year, "Choose a month, a day and a year.");

export const dateOfBirthFormSchema = z.object({ dateOfBirth: dateOfBirthSchema });
export type DateOfBirthFormValues = z.infer<typeof dateOfBirthFormSchema>;
