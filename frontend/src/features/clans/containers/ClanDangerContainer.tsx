"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { ClanDangerZone } from "../components/ClanDangerZone";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { runClanAction, useDisbandClan, useTransferClan } from "../hooks/use-clan-actions";
import { useClanMembers } from "../hooks/use-clans";
import type { ClanDetails, ClanMember } from "../model/clan";
import { transferConfirmation, type ClanConfirmation } from "../model/clan-confirmation";
import { clanErrorMessage } from "../model/clan-errors";
import { displayName } from "../model/clan-labels";
import { memberActions } from "../model/member-actions";

export function ClanDangerContainer({ clan }: { clan: ClanDetails }) {
  const router = useRouter();
  const members = useClanMembers(clan.slug);
  const transfer = useTransferClan(clan.slug);
  const disband = useDisbandClan(clan.slug);
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);
  const { permissions } = clan.viewer;

  if (members.isPending) return <ClanListSkeleton label="Loading members" />;
  if (!members.data) {
    return (
      <ClanMessage
        title="We couldn't load the members"
        text={clanErrorMessage(members.error)}
        onRetry={() => void members.refetch()}
      />
    );
  }

  const askToTransfer = (member: ClanMember) => {
    const name = displayName(member);
    setConfirmation(
      transferConfirmation(name, clan.name, () =>
        runClanAction(() => transfer.mutateAsync(member.username), `${name} now leads the clan.`),
      ),
    );
  };

  const askToDisband = () =>
    setConfirmation({
      title: `Disband ${clan.name}?`,
      text: "Everybody leaves at once and the page is gone. This can't be undone.",
      confirmLabel: "Disband",
      mustType: clan.name,
      onConfirm: (typed) =>
        runClanAction(async () => {
          await disband.mutateAsync(typed);
          router.push("/clans");
        }, `${clan.name} was disbanded.`),
    });

  return (
    <>
      <ClanDangerZone
        successors={
          permissions.includes("transfer_leadership")
            ? members.data.filter((member) => memberActions(clan.viewer, member).canTransfer)
            : null
        }
        onTransfer={askToTransfer}
        onDisband={permissions.includes("disband") ? askToDisband : null}
      />
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </>
  );
}
