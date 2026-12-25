import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import type { ArtistLink } from "../api/artist-links-api";
import { addArtistLinkSchema, artistLinkErrorMessage, toArtistLinkView } from "./artist-links";

const link: ArtistLink = {
  id: 7,
  platform: "x",
  handle: "artist",
  profile_url: "https://x.com/artist",
  verification_code: "senkai-abcd2345",
  status: "pending",
  created_at: "2026-12-25T00:00:00Z",
};

describe("toArtistLinkView", () => {
  it("shows the code only while the link is pending", () => {
    expect(toArtistLinkView(link)).toMatchObject({
      platform: "X",
      handle: "@artist",
      statusLabel: "Pending",
      code: "senkai-abcd2345",
    });
    expect(toArtistLinkView({ ...link, status: "verified" }).code).toBeNull();
    expect(toArtistLinkView({ ...link, status: "rejected" }).code).toBeNull();
  });

  it("does not turn a Pixiv id or another site into an @handle", () => {
    expect(toArtistLinkView({ ...link, platform: "pixiv", handle: "123" }).handle).toBe("123");
    expect(toArtistLinkView({ ...link, platform: "other", handle: "a.com/b" }).handle).toBe("a.com/b");
  });
});

describe("addArtistLinkSchema", () => {
  const messages = (profileUrl: string) =>
    addArtistLinkSchema.safeParse({ profileUrl }).error?.issues.map((issue) => issue.message);

  it("trims the link and gives one error per mistake", () => {
    expect(addArtistLinkSchema.parse({ profileUrl: "  https://x.com/a " }).profileUrl).toBe("https://x.com/a");
    expect(messages("  ")).toEqual(["Paste the link to your art profile."]);
    expect(messages("x.com/a")).toEqual(["The link must start with https://."]);
    expect(messages("javascript:alert(1)")).toEqual(["The link must start with https://."]);
  });
});

describe("artistLinkErrorMessage", () => {
  it("shows the server's message for rule errors only", () => {
    const body = { code: "already_linked", message: "You already added this profile.", fields: null };
    expect(artistLinkErrorMessage(new ApiRequestError(409, body))).toBe(body.message);
    expect(artistLinkErrorMessage(new ApiRequestError(401, body))).toMatch(/sign in/i);
    expect(artistLinkErrorMessage(new ApiRequestError(500, body))).toMatch(/went wrong/);
    expect(artistLinkErrorMessage(new TypeError("network"))).toMatch(/went wrong/);
  });
});
