"use client";

import { useState } from "react";
import { useMyClan } from "@/features/clans";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import { resolveTarget, type TargetChoice } from "../model/clan-target";

/** Where the new post goes. `requestedSlug` is the clan named in the page's address. */
export function usePostTarget(requestedSlug: string | null) {
  const hasClans = useFeatureFlag("clans");
  const mine = useMyClan();
  const [choice, setChoice] = useState<TargetChoice>(null);
  const [membersOnly, setMembersOnly] = useState(false);

  const isSuspended = Boolean(mine.clan?.is_suspended);
  const clan = hasClans && !isSuspended ? mine.clan : null;
  const isKnown = !hasClans || mine.isKnown;
  const target = resolveTarget(choice, requestedSlug, { clan, isKnown });
  return {
    target,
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
