import type { components } from "@/lib/api/schema";

type PostCreate = components["schemas"]["PostCreateIn"];

export interface TargetClan {
  slug: string;
  name: string;
  tag: string;
}

/** What was picked under "Post to"; null while the choice is left to the page's address. */
export type TargetChoice = { kind: "public" } | { kind: "clan"; clan: TargetClan } | null;

export type PostTarget =
  | { status: "public" }
  | { status: "clan"; clan: TargetClan }
  /** The page's address names a clan and it isn't known yet whether it is theirs. */
  | { status: "loading" }
  /** They picked a clan they aren't in any more. Never turns into a public post by itself. */
  | { status: "left"; clan: TargetClan };

/** Where the post goes, from what was picked, the address, and the clan the person is in now. */
export function resolveTarget(
  choice: TargetChoice,
  requestedSlug: string | null,
  mine: { clan: TargetClan | null; isKnown: boolean },
): PostTarget {
  if (choice?.kind === "public") return { status: "public" };
  if (choice?.kind === "clan") {
    if (mine.clan?.slug === choice.clan.slug) return { status: "clan", clan: mine.clan };
    // A failed refresh says nothing about their clan; the server checks again anyway.
    return { status: mine.isKnown ? "left" : "clan", clan: choice.clan };
  }
  if (!requestedSlug) return { status: "public" };
  if (!mine.isKnown) return { status: "loading" };
  return mine.clan?.slug === requestedSlug
    ? { status: "clan", clan: mine.clan }
    : { status: "public" };
}

/** A members-only post needs a clan and can't be in the Apex Gallery, whatever the switches say. */
export function targetPayload(
  target: PostTarget,
  switches: { membersOnly: boolean; gallery: boolean },
): Required<Pick<PostCreate, "audience" | "include_in_gallery">> & { clan_slug: string | null } {
  const clanSlug = target.status === "clan" ? target.clan.slug : null;
  const isMembersOnly = clanSlug !== null && switches.membersOnly;
  return {
    clan_slug: clanSlug,
    audience: isMembersOnly ? "clan" : "public",
    include_in_gallery: switches.gallery && !isMembersOnly,
  };
}
