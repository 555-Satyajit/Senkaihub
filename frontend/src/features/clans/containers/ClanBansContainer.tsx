"use client";

import { Button } from "@/components/ui/button";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { ClanPersonRow } from "../components/ClanPersonRow";
import { runClanAction, useClanBans, useUnbanMember } from "../hooks/use-clan-actions";
import { clanErrorMessage } from "../model/clan-errors";
import { clanDate, displayName } from "../model/clan-labels";

export function ClanBansContainer({ slug }: { slug: string }) {
  const bans = useClanBans(slug);
  const unban = useUnbanMember(slug);

  if (bans.isPending) return <ClanListSkeleton label="Loading bans" />;
  if (!bans.data) {
    return (
      <ClanMessage
        title="We couldn't load the bans"
        text={clanErrorMessage(bans.error)}
        onRetry={() => void bans.refetch()}
      />
    );
  }
  if (bans.data.length === 0) {
    return <ClanMessage title="Nobody is banned" text="Ban somebody from the Members tab." />;
  }
  return (
    <ul className="divide-y divide-border/30">
      {bans.data.map(({ user, reason, banned_by, created_at }) => {
        const name = displayName(user);
        return (
          <ClanPersonRow
            key={user.username}
            person={user}
            detail={`Banned ${clanDate(created_at)}${banned_by ? ` by @${banned_by}` : ""}`}
            text={reason}
            actions={
              <Button
                type="button"
                variant="outline"
                aria-label={`Unban ${name}`}
                disabled={unban.isPending}
                onClick={() =>
                  void runClanAction(
                    () => unban.mutateAsync(user.username),
                    `${name} can join or apply again.`,
                  )
                }
              >
                Unban
              </Button>
            }
          />
        );
      })}
    </ul>
  );
}
