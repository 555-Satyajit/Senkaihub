import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import { NOTE_MAX_LENGTH } from "./report-note";
import {
  canReportPost,
  reportFailure,
  reportSchema,
  toReportPayload,
} from "./report-post";

const problems = (values: unknown) => {
  const result = reportSchema.safeParse(values);
  return result.success ? {} : Object.fromEntries(result.error.issues.map((i) => [i.path[0], i.message]));
};

describe("reportSchema", () => {
  it("needs a reason", () => {
    expect(problems({ sourceUrl: "", note: "" })).toEqual({ reason: "Choose a reason." });
  });

  it("requires a source link for stolen art only", () => {
    expect(problems({ reason: "stolen_art", sourceUrl: "  ", note: "" })).toEqual({
      sourceUrl: "Add a link to the original artwork.",
    });
    expect(problems({ reason: "stolen_art", sourceUrl: "https://pixiv.net/1", note: "" })).toEqual({});
    expect(problems({ reason: "spam", sourceUrl: "", note: "" })).toEqual({});
  });

  it("rejects links that aren't full web addresses", () => {
    for (const sourceUrl of ["pixiv.net/1", "javascript:alert(1)", `https://a.test/${"x".repeat(500)}`]) {
      expect(problems({ reason: "stolen_art", sourceUrl, note: "" }).sourceUrl).toMatch(/full public link/);
    }
  });

  it("ignores a leftover link once the reason no longer needs one", () => {
    expect(problems({ reason: "nsfw", sourceUrl: "not a link", note: "" })).toEqual({});
  });

  it("limits the note", () => {
    expect(problems({ reason: "other", sourceUrl: "", note: "x".repeat(NOTE_MAX_LENGTH) })).toEqual({});
    expect(problems({ reason: "other", sourceUrl: "", note: "x".repeat(NOTE_MAX_LENGTH + 1) }).note).toMatch(/500/);
  });
});

describe("toReportPayload", () => {
  it("sends the link only for stolen art", () => {
    const values = { sourceUrl: "https://pixiv.net/1", note: "same piece" };
    expect(toReportPayload("p1", { ...values, reason: "stolen_art" })).toEqual({
      post_id: "p1", reason: "stolen_art", source_url: "https://pixiv.net/1", note: "same piece",
    });
    expect(toReportPayload("p1", { ...values, reason: "spam" }).source_url).toBe("");
  });
});

describe("reportFailure", () => {
  const failure = (status: number, code: string) =>
    reportFailure(new ApiRequestError(status, { code, message: "From the server" }));

  it("puts each server error where it belongs", () => {
    expect(failure(409, "already_reported")).toMatchObject({ field: "reason", message: expect.stringMatching(/already reported/) });
    expect(failure(429, "too_many_reports")).toMatchObject({ field: "root", message: expect.stringMatching(/tomorrow/) });
    expect(failure(400, "source_url_required")).toMatchObject({ field: "sourceUrl", message: expect.stringMatching(/original/) });
    expect(failure(400, "invalid_source_url")).toMatchObject({ field: "sourceUrl", message: expect.stringMatching(/can’t be used/) });
  });

  it("shows the server's message for anything else, or a connection message", () => {
    expect(failure(403, "onboarding_required")).toEqual({ field: "root", message: "From the server" });
    expect(reportFailure(new TypeError("Failed to fetch")).message).toMatch(/connection/);
  });
});

describe("canReportPost", () => {
  it("is for signed-in people looking at someone else's post", () => {
    expect(canReportPost("aki", "ren")).toBe(true);
    expect(canReportPost("aki", "aki")).toBe(false);
    expect(canReportPost(null, "ren")).toBe(false);
  });
});
