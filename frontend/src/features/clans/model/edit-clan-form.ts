import type { ClanDetails, ClanUpdatePayload } from "./clan";
import { CLAN_ROLES } from "./clan-labels";
import { filledTitles, type ClanFormValues } from "./create-clan-form";

/** The clan as it is now, in the form's shape. */
export function clanFormDefaults(clan: ClanDetails): ClanFormValues {
  return {
    name: clan.name,
    tag: clan.tag,
    motto: clan.motto,
    focus: clan.focus.slug,
    joinPolicy: clan.join_policy,
    description: clan.description,
    roleTitles: {
      leader: clan.role_titles.leader ?? "",
      co_leader: clan.role_titles.co_leader ?? "",
      officer: clan.role_titles.officer ?? "",
      member: clan.role_titles.member ?? "",
    },
  };
}

export interface ImageChange {
  /** A new, finished upload. */
  uploadId: string | null;
  /** The clan's current image should go. A new upload wins over this. */
  isRemoved: boolean;
}

/**
 * Only what changed, so saving one field never undoes somebody else's edit of another. The tag is
 * never sent: a clan keeps it.
 */
export function toClanUpdate(
  initial: ClanFormValues,
  values: ClanFormValues,
  images: { crest: ImageChange; banner: ImageChange },
): ClanUpdatePayload {
  const payload: ClanUpdatePayload = {};
  if (values.name !== initial.name) payload.name = values.name;
  if (values.motto !== initial.motto) payload.motto = values.motto;
  if (values.focus !== initial.focus) payload.focus = values.focus;
  if (values.joinPolicy !== initial.joinPolicy) payload.join_policy = values.joinPolicy;
  if (values.description !== initial.description) payload.description = values.description;
  // The server replaces the titles as a whole, so one change sends them all.
  if (CLAN_ROLES.some((role) => values.roleTitles[role] !== initial.roleTitles[role])) {
    payload.role_titles = filledTitles(values.roleTitles);
  }
  if (images.crest.uploadId) payload.crest_upload_id = images.crest.uploadId;
  else if (images.crest.isRemoved) payload.crest_upload_id = null;
  if (images.banner.uploadId) payload.banner_upload_id = images.banner.uploadId;
  else if (images.banner.isRemoved) payload.banner_upload_id = null;
  return payload;
}
