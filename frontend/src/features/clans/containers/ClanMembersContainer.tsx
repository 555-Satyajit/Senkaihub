"use client";

import { useState } from "react";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMemberList } from "../components/ClanMemberList";
import { ClanMemberMenu, type MemberRemoval } from "../components/ClanMemberMenu";
import { ClanMessage } from "../components/ClanMessage";
import { useMuteMember } from "../hooks/use-chat-rooms";
import {
  runClanAction,
  useBanMember,
  useChangeRole,
  useKickMember,
  useTransferClan,
} from "../hooks/use-clan-actions";
import { useClanMembers } from "../hooks/use-clans";
import type { AssignableRole, ClanDetails, ClanMember, MuteHours } from "../model/clan";
import {
  BAN_REASON_MAX,
  transferConfirmation,
  type ClanConfirmation,
} from "../model/clan-confirmation";
import { clanErrorMessage } from "../model/clan-errors";
import { displayName, roleTitle } from "../model/clan-labels";
import { hasMemberActions, memberActions } from "../model/member-actions";

export function ClanMembersContainer({ clan }: { clan: ClanDetails }) {
  const members = useClanMembers(clan.slug);
  const changeRole = useChangeRole(clan.slug);
  const kick = useKickMember(clan.slug);
  const ban = useBanMember(clan.slug);
  const transfer = useTransferClan(clan.slug);
  const mute = useMuteMember(clan.slug);
  const hasChat = useFeatureFlag("clans.chat");
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);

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

  const setRole = (member: ClanMember, role: AssignableRole) =>
    void runClanAction(
      () => changeRole.mutateAsync({ username: member.username, role }),
      `${displayName(member)} is now ${roleTitle(role, clan.role_titles)}.`,
    );

  const setMute = (member: ClanMember, hours: MuteHours | null) =>
    void runClanAction(
      () => mute.mutateAsync({ username: member.username, hours }),
      hours ? `${displayName(member)} is muted.` : `${displayName(member)} can write again.`,
    );

  const ask = (member: ClanMember, action: MemberRemoval) => {
    const name = displayName(member);
    const { username } = member;
    const questions: Record<MemberRemoval, ClanConfirmation> = {
      kick: {
        title: `Kick ${name}?`,
        text: "They can join or apply again. Ban them to prevent that.",
        confirmLabel: "Kick",
        onConfirm: () => runClanAction(() => kick.mutateAsync(username), `${name} was kicked.`),
      },
      ban: {
        title: `Ban ${name}?`,
        text: "They leave the clan and can't join or apply until somebody unbans them.",
        confirmLabel: "Ban",
        note: { label: "Reason (optional)", maxLength: BAN_REASON_MAX },
        onConfirm: (reason) =>
          runClanAction(() => ban.mutateAsync({ username, reason }), `${name} was banned.`),
      },
      transfer: transferConfirmation(name, clan.name, () =>
        runClanAction(() => transfer.mutateAsync(username), `${name} now leads the clan.`),
      ),
    };
    setConfirmation(questions[action]);
  };

  return (
    <>
      <ClanMemberList
        members={members.data}
        maxMembers={clan.max_members}
        titles={clan.role_titles}
        renderActions={(member) => {
          const actions = memberActions(clan.viewer, member);
          return hasMemberActions(actions) ? (
            <ClanMemberMenu
              member={member}
              actions={actions}
              titles={clan.role_titles}
              isBusy={changeRole.isPending}
              onChangeRole={(role) => setRole(member, role)}
              onMute={hasChat ? (hours) => setMute(member, hours) : undefined}
              onAsk={(action) => ask(member, action)}
            />
          ) : null;
        }}
      />
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </>
  );
}
