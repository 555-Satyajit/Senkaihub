import type { Metadata } from "next";
import { isApiErrorBody, type ApiErrorBody } from "@/lib/api/errors";

/** Where a locked post is and when it opens. The API says nothing else about it. */
export type VaultLock = NonNullable<ApiErrorBody["vault"]>;

/** The lock in an API answer, or null when it failed for another reason. */
export function vaultLockOf(body: unknown): VaultLock | null {
  return isApiErrorBody(body) && body.code === "vault_locked" ? (body.vault ?? null) : null;
}

/** The same for every locked post, so a link preview gives nothing away, not even the series. */
export const LOCKED_POST_METADATA: Metadata = {
  title: "Locked post | SenkaiHub",
  description: "This post is in a spoiler vault and opens once you get that far.",
  robots: { index: false },
};
