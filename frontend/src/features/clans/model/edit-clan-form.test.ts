import { describe, expect, it } from "vitest";
import type { ClanDetails } from "./clan";
import { clanFormSchema, type ClanFormValues } from "./create-clan-form";
import { clanFormDefaults, toClanUpdate } from "./edit-clan-form";

const clan: ClanDetails = {
  slug: "shadow-garden",
  name: "Shadow Garden",
  tag: "SG",
  crest_url: "https://cdn/crest.webp",
  motto: "We move in the dark.",
  focus: { slug: "theory", name: "Theory" },
  join_policy: "approval",
  banner_url: "",
  member_count: 3,
  max_members: 50,
  season_vp: null,
  season_rank: null,
  awards: [],
  description: "Tea & plots.",
  role_titles: { leader: "Shadow" },
  created_at: "2027-01-01T00:00:00Z",
  is_suspended: false,
  leader: null,
  viewer: { role: "leader", permissions: ["edit_clan"], has_pending_application: false },
};
const untouched = { uploadId: null, isRemoved: false };
const noImages = { crest: untouched, banner: untouched };
const initial = clanFormDefaults(clan);
const edit = (changes: Partial<ClanFormValues>) =>
  toClanUpdate(initial, { ...initial, ...changes }, noImages);

describe("editing a clan", () => {
  it("starts from the clan as it is, and that is valid", () => {
    expect(initial.roleTitles).toEqual({ leader: "Shadow", co_leader: "", officer: "", member: "" });
    expect(clanFormSchema.parse(initial)).toEqual(initial);
  });

  it("sends nothing when nothing changed", () => {
    expect(edit({})).toEqual({});
  });

  it("sends only the fields that changed", () => {
    expect(edit({ motto: "", joinPolicy: "open" })).toEqual({ motto: "", join_policy: "open" });
  });

  it("sends every title when one changed, because the server replaces them all", () => {
    expect(edit({ roleTitles: { ...initial.roleTitles, officer: "Number" } })).toEqual({
      role_titles: { leader: "Shadow", officer: "Number" },
    });
    expect(edit({ roleTitles: { ...initial.roleTitles, leader: "" } })).toEqual({ role_titles: {} });
  });

  it("replaces an image, or removes it with null", () => {
    expect(
      toClanUpdate(initial, initial, {
        crest: { uploadId: null, isRemoved: true },
        banner: { uploadId: "new", isRemoved: true },
      }),
    ).toEqual({ crest_upload_id: null, banner_upload_id: "new" });
  });

  it("never sends the tag", () => {
    expect(edit({ tag: "NEW" })).toEqual({});
  });
});
