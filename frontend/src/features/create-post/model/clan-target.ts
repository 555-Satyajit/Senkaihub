import type { ClanVault } from "@/features/clans";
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
  | { status: "left"; clan: TargetClan }
  /** The spoiler vault named in the page's address. */
  | { status: "vault"; clanSlug: string; vault: ClanVault }
  /** That vault can't be used, or not yet. Never turns into another kind of post by itself. */
  | { status: "vault-loading" | "vault-missing" | "vault-failed" };

/** The vault's number in the page's address, or null when it can't be one. */
export const parseVaultId = (value: string): number | null =>
  /^[1-9]\d{0,14}$/.test(value) ? Number(value) : null;

/** Where a post goes whose address names a vault, from what is known about that vault. */
export function resolveVaultTarget(
  clanSlug: string | null,
  lookup: { vault: ClanVault | null; isMissing: boolean; error: unknown },
): PostTarget {
  if (!clanSlug || lookup.isMissing) return { status: "vault-missing" };
  if (lookup.vault) return { status: "vault", clanSlug, vault: lookup.vault };
  return { status: lookup.error ? "vault-failed" : "vault-loading" };
}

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

type TargetPayload = Required<
  Pick<PostCreate, "audience" | "include_in_gallery" | "vault_id" | "unlock_unit">
> & { clan_slug: string | null };

/**
 * A members-only post needs a clan and can't be in the Apex Gallery, whatever the switches say.
 * In a vault only its members see the post, once they reach `unlockUnit`.
 */
export function targetPayload(
  target: PostTarget,
  switches: { membersOnly: boolean; gallery: boolean; unlockUnit?: number | null },
): TargetPayload {
  if (target.status === "vault") {
    return {
      clan_slug: target.clanSlug,
      audience: "clan",
      include_in_gallery: false,
      vault_id: target.vault.id,
      unlock_unit: switches.unlockUnit ?? null,
    };
  }
  const clanSlug = target.status === "clan" ? target.clan.slug : null;
  const isMembersOnly = clanSlug !== null && switches.membersOnly;
  return {
    clan_slug: clanSlug,
    audience: isMembersOnly ? "clan" : "public",
    include_in_gallery: switches.gallery && !isMembersOnly,
    vault_id: null,
    unlock_unit: null,
  };
}
