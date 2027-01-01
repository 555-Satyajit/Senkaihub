import type { ClanEventEntry, ClanRole } from "./clan";
import { ROLE_LABELS } from "./clan-labels";

const FIELD_LABELS: Record<string, string> = {
  name: "name",
  motto: "motto",
  description: "description",
  focus: "focus",
  join_policy: "way to join",
  role_titles: "role titles",
  crest: "crest",
  banner: "banner",
};

function list(words: string[]): string {
  return words.length > 1
    ? `${words.slice(0, -1).join(", ")} and ${words[words.length - 1]}`
    : (words[0] ?? "");
}

/** One line of the activity log, as a sentence. */
export function clanEventText(event: ClanEventEntry): string {
  // Names are missing for deleted accounts and for what the site did itself.
  const actor = event.actor ? `@${event.actor}` : "Someone";
  const target = event.target ? `@${event.target}` : "someone";
  const role = (event.role as ClanRole | null) ?? "member";

  switch (event.kind) {
    case "created":
      return `${actor} created the clan`;
    case "updated": {
      const fields = event.fields.map((field) => FIELD_LABELS[field] ?? field);
      return `${actor} changed the clan’s ${list(fields) || "profile"}`;
    }
    case "joined":
      return event.actor && event.target && event.actor !== event.target
        ? `${target} joined, let in by ${actor}`
        : `${event.target ? target : "Someone"} joined`;
    case "left":
      return event.reason === "account_deleted"
        ? "A member left because their account was deleted"
        : `${actor} left`;
    case "kicked":
      return `${actor} removed ${target}`;
    case "banned":
      return `${actor} banned ${target}`;
    case "unbanned":
      return `${actor} unbanned ${target}`;
    case "role_changed":
      return `${actor} changed ${target}’s role to ${ROLE_LABELS[role].toLowerCase()}`;
    case "leader_changed":
      return event.reason === "inactive"
        ? `${event.target ? target : "Someone"} became the leader because the last one was inactive`
        : `${actor} handed the clan to ${target}`;
    case "application_accepted":
      return `${actor} accepted ${target}’s application`;
    case "application_rejected":
      return `${actor} turned down ${target}’s application`;
    case "disbanded":
      return "The clan was disbanded";
    case "post_pinned":
      return `${actor} pinned a post by ${target}`;
    case "post_unpinned":
      return `${actor} unpinned a post by ${target}`;
    case "post_removed":
      return `${actor} removed a post by ${target} from the clan`;
    case "suspended":
      return "SenkaiHub suspended the clan";
    case "unsuspended":
      return "SenkaiHub lifted the suspension";
    case "name_reset":
      return "SenkaiHub reset the clan’s name";
    case "images_cleared":
      return "SenkaiHub removed the clan’s images";
    case "invite_created":
      return event.target ? `${actor} invited ${target}` : `${actor} created an invite link`;
    case "invite_revoked":
      if (event.was_declined) return `${actor} declined their invite`;
      return event.target
        ? `${actor} withdrew the invite for ${target}`
        : `${actor} revoked an invite link`;
  }
}
