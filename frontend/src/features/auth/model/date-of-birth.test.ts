import { expect, it } from "vitest";
import {
  dateOfBirthFormSchema,
  dayOptions,
  MONTH_OPTIONS,
  NO_DATE,
  toIsoDate,
  withPart,
  yearOptions,
} from "./date-of-birth";

it.each([
  [{ month: "", year: "" }, 31],
  [{ month: "4", year: "" }, 30],
  [{ month: "2", year: "" }, 29],
  [{ month: "2", year: "2008" }, 29],
  [{ month: "2", year: "2011" }, 28],
  [{ month: "2", year: "1900" }, 28],
])("offers only days that exist: %o", (parts, days) => {
  expect(dayOptions({ ...NO_DATE, ...parts })).toHaveLength(days);
});

it("takes back a day that the new month or year doesn't have", () => {
  const leapDay = { month: "2", day: "29", year: "2008" };
  expect(withPart(leapDay, { year: "2011" })).toEqual({ month: "2", day: "", year: "2011" });
  expect(withPart(leapDay, { year: "2012" }).day).toBe("29");
  expect(withPart({ month: "1", day: "31", year: "" }, { month: "3" }).day).toBe("31");
});

it("writes the date as the API takes it", () => {
  expect(toIsoDate({ month: "1", day: "2", year: "2011" })).toBe("2011-01-02");
});

it("lists the months by name and the years back to 120 years ago", () => {
  expect([MONTH_OPTIONS[0].label, MONTH_OPTIONS[11].label]).toEqual(["January", "December"]);
  const years = yearOptions(2027);
  expect([years[0].value, years.at(-1)?.value]).toEqual(["2027", "1907"]);
});

it("needs all three parts", () => {
  const isComplete = (dateOfBirth: object) => dateOfBirthFormSchema.safeParse({ dateOfBirth }).success;
  expect(isComplete({ month: "1", day: "2", year: "2026" })).toBe(true); // the server decides
  expect(isComplete({ month: "1", day: "", year: "2011" })).toBe(false);
});
