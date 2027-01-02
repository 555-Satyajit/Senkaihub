import { expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import { simpleReportFailure, simpleReportSchema } from "./report-simple";
import { NOTE_MAX_LENGTH } from "./report-note";

it("needs a reason and limits the note", () => {
  const isValid = (values: unknown) => simpleReportSchema.safeParse(values).success;
  expect(isValid({ reason: "offensive", note: "" })).toBe(true);
  expect(isValid({ reason: "", note: "" })).toBe(false);
  expect(isValid({ reason: "spam", note: "x".repeat(NOTE_MAX_LENGTH + 1) })).toBe(false);
});

it("explains a refused report", () => {
  const refused = (code: string) =>
    simpleReportFailure(new ApiRequestError(409, { code, message: "From the server" }), "clan");
  expect(refused("already_reported")).toMatch(/already reported this clan/);
  expect(refused("onboarding_required")).toBe("From the server");
  expect(simpleReportFailure(new TypeError("Failed to fetch"), "clan")).toMatch(/connection/);
});
