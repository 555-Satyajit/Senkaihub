import { expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import { clanReportFailure, clanReportSchema } from "./report-clan";
import { NOTE_MAX_LENGTH } from "./report-note";

it("needs a reason and limits the note", () => {
  const isValid = (values: unknown) => clanReportSchema.safeParse(values).success;
  expect(isValid({ reason: "offensive", note: "" })).toBe(true);
  expect(isValid({ note: "" })).toBe(false);
  expect(isValid({ reason: "spam", note: "x".repeat(NOTE_MAX_LENGTH + 1) })).toBe(false);
});

it("explains a refused report", () => {
  const refused = (code: string) =>
    clanReportFailure(new ApiRequestError(409, { code, message: "From the server" }));
  expect(refused("already_reported")).toMatch(/already reported this clan/);
  expect(refused("onboarding_required")).toBe("From the server");
  expect(clanReportFailure(new TypeError("Failed to fetch"))).toMatch(/connection/);
});
