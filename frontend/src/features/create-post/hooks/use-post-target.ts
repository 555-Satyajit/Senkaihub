"use client";

import { useState } from "react";
import { useClanVault, useMyClan } from "@/features/clans";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import {
  parseVaultId,
  resolveTarget,
  resolveVaultTarget,
  type TargetChoice,
} from "../model/clan-target";

/** Where the new post goes. Both arguments come from the page's address. */
export function usePostTarget(requestedSlug: string | null, requestedVault: string | null) {
  const hasClans = useFeatureFlag("clans");
  const mine = useMyClan();
  const [choice, setChoice] = useState<TargetChoice>(null);
  const [membersOnly, setMembersOnly] = useState(false);
  const lookup = useClanVault(
    requestedSlug ?? "",
    requestedVault === null ? null : parseVaultId(requestedVault),
    requestedSlug !== null,
  );

  const isSuspended = Boolean(mine.clan?.is_suspended);
  const clan = hasClans && !isSuspended ? mine.clan : null;
  const isKnown = !hasClans || mine.isKnown;
  const target =
    requestedVault === null
      ? resolveTarget(choice, requestedSlug, { clan, isKnown })
      : resolveVaultTarget(requestedSlug, lookup);
  return {
    target,
    /** The address names a vault. Then there is nothing to pick, whether it can be used or not. */
    isForVault: requestedVault !== null,
    vaultError: lookup.error,
    retryVault: lookup.retry,
    /** The clan they could post to, or null. */
    clan,
    /** They have a clan, but nothing can be posted there. */
    isSuspended,
    hasClans,
    isKnown,
    isError: hasClans && mine.isError,
    retry: mine.retry,
    pickPublic: () => setChoice({ kind: "public" }),
    pickClan: () => clan && setChoice({ kind: "clan", clan }),
    isMembersOnly: target.status === "clan" && membersOnly,
    setMembersOnly,
  };
}
