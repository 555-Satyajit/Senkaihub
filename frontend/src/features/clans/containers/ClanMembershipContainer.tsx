"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Skeleton } from "@/components/ui/skeleton";
import { loginPath, useCurrentUser } from "@/features/auth";
import { ApplyToClanDialog } from "../components/ApplyToClanDialog";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { ClanMembershipButton } from "../components/ClanMembershipButton";
import { ClanMembershipError } from "../components/ClanMembershipError";
import {
  runClanAction,
  useCancelApplication,
  useJoinClan,
  useLeaveClan,
} from "../hooks/use-clan-actions";
import { useMyClan } from "../hooks/use-clans";
import type { ClanDetails } from "../model/clan";
import type { ClanConfirmation } from "../model/clan-confirmation";
import { roleTitle } from "../model/clan-labels";
import { joinState } from "../model/join-state";

/** About yourself, where the shared messages speak of somebody else. */
const ABOUT_YOU = { already_in_clan: "You're already in a clan. Leave it first." };

export function ClanMembershipContainer({ clan }: { clan: ClanDetails }) {
  const router = useRouter();
  const { user } = useCurrentUser();
  const mine = useMyClan();
  const join = useJoinClan(clan.slug);
  const cancel = useCancelApplication(clan.slug);
  const leave = useLeaveClan(clan.slug);
  const [isApplying, setIsApplying] = useState(false);
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);

  const role = clan.viewer.role;
  if (!role && mine.isError) return <ClanMembershipError onRetry={mine.retry} />;
  if (!role && !mine.isKnown) return <Skeleton className="h-9 w-28 rounded-lg" />;

  const isLast = clan.member_count === 1;
  const askToLeave = () =>
    setConfirmation({
      title: `Leave ${clan.name}?`,
      text: isLast
        ? "You're the only member, so the clan is disbanded when you leave."
        : "You can join another clan afterwards.",
      confirmLabel: isLast ? "Leave and disband" : "Leave",
      onConfirm: () =>
        runClanAction(async () => {
          await leave.mutateAsync();
          if (isLast) router.push("/clans");
        }, `You left ${clan.name}.`),
    });

  return (
    <>
      <ClanMembershipButton
        state={joinState(clan, { isSignedIn: Boolean(user), hasClan: Boolean(mine.clan) })}
        roleTitle={role ? roleTitle(role, clan.role_titles) : ""}
        signInHref={loginPath(`/clan/${clan.slug}`)}
        isBusy={join.isPending || cancel.isPending || leave.isPending}
        onJoin={() =>
          void runClanAction(() => join.mutateAsync(""), `Welcome to ${clan.name}!`, ABOUT_YOU)
        }
        onApply={() => setIsApplying(true)}
        onCancel={() => void runClanAction(() => cancel.mutateAsync(), "Application withdrawn.")}
        onLeave={askToLeave}
      />
      <ApplyToClanDialog
        clanName={clan.name}
        open={isApplying}
        onOpenChange={setIsApplying}
        onApply={(message) =>
          runClanAction(() => join.mutateAsync(message), "Application sent.", ABOUT_YOU)
        }
      />
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </>
  );
}
