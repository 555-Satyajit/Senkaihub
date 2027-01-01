"use client";

import { toast } from "@/components/ui/toast";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { InviteForms } from "../components/InviteForms";
import { InviteRow } from "../components/InviteRow";
import { runClanAction } from "../hooks/use-clan-actions";
import { useClanInvites, useCreateInvite, useRevokeInvite } from "../hooks/use-clan-invites";
import type { ClanInviteInput } from "../model/clan";
import { clanErrorMessage } from "../model/clan-errors";
import { inviteUrl } from "../model/invite-state";

/** About the person being invited, where the shared messages speak of something else. */
const ABOUT_INVITEE = {
  already_in_clan: "They're already in this clan.",
  banned_from_clan: "They're banned from this clan. Unban them first.",
  member_not_found: "Nobody has that username.",
};

async function copyLink(code: string) {
  try {
    await navigator.clipboard.writeText(inviteUrl(window.location.origin, code));
    toast.add({ type: "success", title: "Link copied." });
  } catch {
    // Not allowed by the browser: show it, so it can still be copied by hand.
    toast.add({
      type: "info",
      title: "Copy this link",
      description: inviteUrl(window.location.origin, code),
    });
  }
}

export function ClanInvitesContainer({ slug }: { slug: string }) {
  const invites = useClanInvites(slug);
  const create = useCreateInvite(slug);
  const revoke = useRevokeInvite(slug);

  const createInvite = async (input: ClanInviteInput) => {
    let isCreated = false;
    await runClanAction(
      async () => {
        await create.mutateAsync(input);
        isCreated = true;
      },
      input.username ? `Invited @${input.username}.` : "Link created. Copy it below.",
      ABOUT_INVITEE,
    );
    return isCreated;
  };

  return (
    <div className="flex flex-col gap-4">
      <InviteForms isBusy={create.isPending} onCreate={createInvite} />
      {invites.isPending && <ClanListSkeleton label="Loading invites" />}
      {invites.isError && !invites.data && (
        <ClanMessage
          title="We couldn't load the invites"
          text={clanErrorMessage(invites.error)}
          onRetry={() => void invites.refetch()}
        />
      )}
      {invites.data?.length === 0 && (
        <ClanMessage title="No open invites" text="New ones show up here until they are used." />
      )}
      {invites.data && invites.data.length > 0 && (
        <ul className="divide-y divide-border/30">
          {invites.data.map((invite) => (
            <InviteRow
              key={invite.id}
              invite={invite}
              isBusy={revoke.isPending}
              onCopy={() => void copyLink(invite.code)}
              onRevoke={() =>
                void runClanAction(() => revoke.mutateAsync(invite.id), "Invite revoked.")
              }
            />
          ))}
        </ul>
      )}
    </div>
  );
}
