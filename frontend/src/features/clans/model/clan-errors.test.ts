import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import {
  clanErrorCode,
  clanErrorMessage,
  isOutdatedClanError,
  UNKNOWN_CLAN_ERROR,
} from "./clan-errors";

const apiError = (status: number, code: string, message = "From the server.") =>
  new ApiRequestError(status, { code, message, fields: null });

describe("clanErrorMessage", () => {
  it("explains a known code", () => {
    expect(clanErrorMessage(apiError(409, "clan_full"))).toBe("This clan is full.");
  });

  it("explains that clans are switched off", () => {
    expect(clanErrorMessage(apiError(400, "FEATURE_DISABLED"))).toContain("switched off");
  });

  it("keeps the server's message for codes it doesn't reword", () => {
    expect(clanErrorMessage(apiError(400, "invalid_tag", "Use 2-5 letters or numbers."))).toBe(
      "Use 2-5 letters or numbers.",
    );
  });

  it("lets one place reword a code", () => {
    const error = apiError(409, "already_in_clan");
    expect(clanErrorMessage(error, { already_in_clan: "Leave your clan first." })).toBe(
      "Leave your clan first.",
    );
  });

  it("has a plain message for a lost connection or an answer without a body", () => {
    expect(clanErrorMessage(new TypeError("Failed to fetch"))).toBe(UNKNOWN_CLAN_ERROR);
    expect(clanErrorMessage(new ApiRequestError(502, "<html>"))).toBe(UNKNOWN_CLAN_ERROR);
    expect(clanErrorMessage(null)).toBe(UNKNOWN_CLAN_ERROR);
  });
});

describe("clanErrorCode", () => {
  it("reads the code, or gives null when there is none", () => {
    expect(clanErrorCode(apiError(409, "name_taken"))).toBe("name_taken");
    expect(clanErrorCode(new Error("offline"))).toBeNull();
  });
});

describe("isOutdatedClanError", () => {
  it("is true when somebody else acted first", () => {
    expect(isOutdatedClanError(apiError(409, "application_closed"))).toBe(true);
    expect(isOutdatedClanError(apiError(404, "member_not_found"))).toBe(true);
    expect(isOutdatedClanError(apiError(403, "insufficient_role"))).toBe(true);
  });

  it("is false for bad input and server faults", () => {
    expect(isOutdatedClanError(apiError(422, "validation_error"))).toBe(false);
    expect(isOutdatedClanError(new ApiRequestError(500, null))).toBe(false);
    expect(isOutdatedClanError(new Error("offline"))).toBe(false);
  });
});
