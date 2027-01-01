import { Copy, Link2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ClanInvite } from "../model/clan";
import { clanDate, displayName } from "../model/clan-labels";

interface InviteRowProps {
  invite: ClanInvite;
  isBusy: boolean;
  onCopy: () => void;
  onRevoke: () => void;
}

/** An open invite: a link to copy, or the person it waits for. */
export function InviteRow({ invite, isBusy, onCopy, onRevoke }: InviteRowProps) {
  const { invitee } = invite;
  const title = invitee ? displayName(invitee) : "Invite link";
  const details = [
    invitee ? `@${invitee.username}` : `${invite.uses} of ${invite.max_uses} used`,
    `until ${clanDate(invite.expires_at)}`,
    invite.created_by && `by @${invite.created_by}`,
  ];
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-0">
        <p className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
          {!invitee && <Link2 aria-hidden="true" className="size-4 shrink-0 text-accent" />}
          <span className="truncate">{title}</span>
        </p>
        <p className="text-xs text-muted-foreground">{details.filter(Boolean).join(" · ")}</p>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        {!invitee && (
          <Button type="button" variant="outline" onClick={onCopy}>
            <Copy aria-hidden="true" />
            Copy link
          </Button>
        )}
        <Button
          type="button"
          variant="ghost"
          aria-label={invitee ? `Revoke the invite for ${title}` : "Revoke this link"}
          disabled={isBusy}
          onClick={onRevoke}
        >
          Revoke
        </Button>
      </div>
    </li>
  );
}
