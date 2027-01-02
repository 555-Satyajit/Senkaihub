import { z } from "zod";
import { ApiRequestError } from "@/lib/api/errors";
import type { ClanCreatePayload, ClanRole, RoleTitles } from "./clan";
import { CLAN_ROLES, JOIN_POLICIES } from "./clan-labels";
import { clanErrorMessage } from "./clan-errors";

// Mirrors backend apps/clans/text.py. The server re-checks everything, plus the blocklist.
export const NAME_MIN = 3;
export const NAME_MAX = 40;
export const TAG_MAX = 5;
export const MOTTO_MAX = 160;
export const DESCRIPTION_MAX = 1000;
export const TITLE_MAX = 30;

const NAME_RULE = `Use ${NAME_MIN}-${NAME_MAX} characters, with at least one letter or number.`;
const TAG_RULE = "Use 2-5 letters or numbers.";

const atMost = (max: number) => z.string().trim().max(max, `Use ${max} characters or fewer.`);
const title = atMost(TITLE_MAX);

export const clanFormSchema = z.object({
  name: z
    .string()
    .transform((name) => name.trim().replace(/\s+/g, " "))
    .pipe(z.string().min(NAME_MIN, NAME_RULE).max(NAME_MAX, NAME_RULE).regex(/[\p{L}\p{N}]/u, NAME_RULE)),
  tag: z
    .string()
    .trim()
    .regex(/^[A-Za-z0-9]{2,5}$/, TAG_RULE)
    .transform((tag) => tag.toUpperCase()),
  motto: atMost(MOTTO_MAX),
  /** A tag's slug, or empty for the default one. The server checks that it can be chosen. */
  focus: z.string(),
  roleTitles: z.object({ leader: title, co_leader: title, officer: title, member: title }),
  joinPolicy: z.enum(JOIN_POLICIES),
  description: atMost(DESCRIPTION_MAX),
});

export type ClanFormValues = z.infer<typeof clanFormSchema>;

export const EMPTY_CLAN_FORM: ClanFormValues = {
  name: "",
  tag: "",
  motto: "",
  focus: "",
  roleTitles: { leader: "", co_leader: "", officer: "", member: "" },
  joinPolicy: "approval",
  description: "",
};

export const CREATE_STEPS = [
  { id: "identity", title: "Identity", fields: ["name", "tag", "motto", "focus"] },
  { id: "roles", title: "Roles", fields: ["roleTitles"] },
  { id: "joining", title: "Joining", fields: ["joinPolicy", "description"] },
] as const satisfies { id: string; title: string; fields: (keyof ClanFormValues)[] }[];

/** An input of the form, one of its images, or the form as a whole. */
export type ClanFormField =
  | Exclude<keyof ClanFormValues, "roleTitles">
  | `roleTitles.${ClanRole}`
  | "root.crest"
  | "root.banner"
  | "root.server";

export interface ClanFormFailure {
  field: ClanFormField;
  message: string;
}

/** The step showing a field, or null for a message about the whole form. */
export function stepOfField(field: ClanFormField): number | null {
  if (field === "root.server") return null;
  if (field.startsWith("root.")) return 0;
  const name = field.split(".")[0];
  return CREATE_STEPS.findIndex((step) => step.fields.some((known) => known === name));
}

/** Only the titles the clan filled in; the others keep their standard names. */
export function filledTitles(titles: ClanFormValues["roleTitles"]): RoleTitles {
  return Object.fromEntries(
    CLAN_ROLES.filter((role) => titles[role].trim()).map((role) => [role, titles[role].trim()]),
  );
}

export function toCreatePayload(
  values: ClanFormValues,
  images: { crest: string | null; banner: string | null },
): ClanCreatePayload {
  return {
    name: values.name,
    tag: values.tag,
    motto: values.motto,
    description: values.description,
    focus: values.focus || null,
    join_policy: values.joinPolicy,
    role_titles: filledTitles(values.roleTitles),
    crest_upload_id: images.crest,
    banner_upload_id: images.banner,
  };
}

/** The API's names for the fields whose names differ here. */
const FIELD_BY_API_NAME: Record<string, ClanFormField> = {
  name: "name",
  tag: "tag",
  motto: "motto",
  description: "description",
  focus: "focus",
  join_policy: "joinPolicy",
  crest_upload_id: "root.crest",
  banner_upload_id: "root.banner",
  ...Object.fromEntries(
    CLAN_ROLES.map((role) => [`role_titles.${role}`, `roleTitles.${role}` as const]),
  ),
};

/** Where the server's answer belongs: beside the input it is about, or above the form. */
export function clanFormFailure(error: unknown): ClanFormFailure {
  const fields = error instanceof ApiRequestError ? error.body?.fields : null;
  for (const [apiName, messages] of Object.entries(fields ?? {})) {
    const field = FIELD_BY_API_NAME[apiName];
    if (field) return { field, message: messages[0] ?? clanErrorMessage(error) };
  }
  return {
    field: "root.server",
    message: clanErrorMessage(error, { already_in_clan: "You're already in a clan. Leave it first." }),
  };
}
