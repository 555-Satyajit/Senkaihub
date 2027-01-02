import { describe, expect, it } from "vitest";
import { ApiRequestError } from "@/lib/api/errors";
import {
  clanFormFailure,
  clanFormSchema,
  EMPTY_CLAN_FORM,
  stepOfField,
  toCreatePayload,
  type ClanFormValues,
} from "./create-clan-form";

const values = (changes: Partial<ClanFormValues> = {}): ClanFormValues => ({
  ...EMPTY_CLAN_FORM,
  name: "Shadow Garden",
  tag: "SG",
  ...changes,
});

/** The first message for each field that was refused. */
function problems(changes: Partial<ClanFormValues>) {
  const result = clanFormSchema.safeParse(values(changes));
  if (result.success) return {};
  return Object.fromEntries(result.error.issues.map((i) => [i.path.join("."), i.message]));
}

describe("clanFormSchema", () => {
  it("accepts the server's limits exactly", () => {
    expect(problems({ name: "a".repeat(3), tag: "A1" })).toEqual({});
    expect(
      problems({
        name: "a".repeat(40),
        tag: "ABCDE",
        motto: "m".repeat(160),
        description: "d".repeat(1000),
        roleTitles: { leader: "t".repeat(30), co_leader: "", officer: "", member: "" },
      }),
    ).toEqual({});
  });

  it("refuses one past each limit", () => {
    expect(Object.keys(problems({ name: "ab" }))).toEqual(["name"]);
    expect(Object.keys(problems({ name: "a".repeat(41) }))).toEqual(["name"]);
    expect(Object.keys(problems({ tag: "A" }))).toEqual(["tag"]);
    expect(Object.keys(problems({ tag: "ABCDEF" }))).toEqual(["tag"]);
    expect(Object.keys(problems({ motto: "m".repeat(161) }))).toEqual(["motto"]);
    expect(Object.keys(problems({ description: "d".repeat(1001) }))).toEqual(["description"]);
    expect(
      Object.keys(problems({ roleTitles: { ...EMPTY_CLAN_FORM.roleTitles, officer: "t".repeat(31) } })),
    ).toEqual(["roleTitles.officer"]);
  });

  it("measures a name after tidying its spaces, as the server does", () => {
    expect(Object.keys(problems({ name: " a   b " }))).toEqual([]);
    expect(clanFormSchema.parse(values({ name: "  Shadow   Garden " })).name).toBe("Shadow Garden");
    expect(Object.keys(problems({ name: "  a  " }))).toEqual(["name"]);
  });

  it("takes names in any script, but not ones of only symbols", () => {
    expect(problems({ name: "影の庭" })).toEqual({});
    expect(Object.keys(problems({ name: "★★★" }))).toEqual(["name"]);
  });

  it("takes only Latin letters and digits in a tag, in capitals", () => {
    expect(Object.keys(problems({ tag: "S-G" }))).toEqual(["tag"]);
    expect(Object.keys(problems({ tag: "影庭" }))).toEqual(["tag"]);
    expect(clanFormSchema.parse(values({ tag: " sg1 " })).tag).toBe("SG1");
  });
});

describe("toCreatePayload", () => {
  it("sends upload ids and only the titles that were filled in", () => {
    const payload = toCreatePayload(
      values({
        motto: "We move in the dark.",
        focus: "theory",
        joinPolicy: "open",
        roleTitles: { leader: "Shadow", co_leader: " ", officer: "", member: "" },
      }),
      { crest: "crest-id", banner: null },
    );
    expect(payload).toEqual({
      name: "Shadow Garden",
      tag: "SG",
      motto: "We move in the dark.",
      description: "",
      focus: "theory",
      join_policy: "open",
      role_titles: { leader: "Shadow" },
      crest_upload_id: "crest-id",
      banner_upload_id: null,
    });
  });
});

it("leaves the focus to the server when none was chosen", () => {
  expect(toCreatePayload(values(), { crest: null, banner: null }).focus).toBeNull();
});

describe("clanFormFailure", () => {
  const fail = (status: number, code: string, fields: Record<string, string[]> | null = null) =>
    clanFormFailure(new ApiRequestError(status, { code, message: "From the server.", fields }));

  it("puts a taken name or tag beside its input, on the first step", () => {
    const name = fail(409, "name_taken", { name: ["That name is already taken."] });
    expect(name).toEqual({ field: "name", message: "That name is already taken." });
    expect(stepOfField(name.field)).toBe(0);
    expect(fail(409, "tag_taken", { tag: ["Taken."] }).field).toBe("tag");
  });

  it("finds the input for blocked words, wherever they are", () => {
    const title = fail(400, "not_allowed", { "role_titles.officer": ["That text is not allowed."] });
    expect(title.field).toBe("roleTitles.officer");
    expect(stepOfField(title.field)).toBe(1);
    const description = fail(400, "not_allowed", { description: ["That text is not allowed."] });
    expect(stepOfField(description.field)).toBe(2);
  });

  it("puts a refused image beside its picker", () => {
    const crest = fail(400, "invalid_image_upload", { crest_upload_id: ["Upload it again."] });
    expect(crest).toEqual({ field: "root.crest", message: "Upload it again." });
    expect(stepOfField(crest.field)).toBe(0);
  });

  it("shows the rest as a message for the whole form", () => {
    for (const [status, code] of [
      [403, "cannot_create_clan"],
      [429, "create_cooldown"],
      [409, "already_in_clan"],
    ] as const) {
      const failure = fail(status, code);
      expect(failure.field).toBe("root.server");
      expect(stepOfField(failure.field)).toBeNull();
    }
    expect(fail(429, "create_cooldown").message).toBe("From the server.");
    expect(fail(409, "already_in_clan").message).toContain("You're already in a clan");
    expect(clanFormFailure(new Error("offline")).field).toBe("root.server");
  });

  it("doesn't lose an error about a field it doesn't know", () => {
    expect(fail(422, "validation_error", { mystery: ["?"] })).toEqual({
      field: "root.server",
      message: "From the server.",
    });
  });
});
