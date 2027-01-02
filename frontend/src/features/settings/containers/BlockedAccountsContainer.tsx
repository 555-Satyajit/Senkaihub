"use client";

import { Button } from "@/components/ui/button";
import { ClanListSkeleton, ClanMessage, ClanPersonRow } from "@/features/clans";
import {
  privacyErrorMessage,
  runPrivacyAction,
  useBlockedAccounts,
  useUnblockUser,
} from "@/features/privacy";

/** "Blocked accounts" on the settings page. */
export function BlockedAccountsContainer() {
  const blocked = useBlockedAccounts();
  const unblock = useUnblockUser();

  if (blocked.isPending) return <ClanListSkeleton label="Loading blocked accounts" />;
  if (!blocked.data) {
    return (
      <ClanMessage
        title="We couldn't load your blocked accounts"
        text={privacyErrorMessage(blocked.error)}
        onRetry={() => void blocked.refetch()}
      />
    );
  }
  if (blocked.data.length === 0) {
    return (
      <ClanMessage
        title="You haven't blocked anybody"
        text="You can block somebody from the menu on their profile."
      />
    );
  }
  return (
    <ul className="divide-y divide-border/30">
      {blocked.data.map((person) => {
        const name = person.display_name || person.username;
        return (
          <ClanPersonRow
            key={person.username}
            person={person}
            detail="You don't see each other"
            actions={
              <Button
                type="button"
                variant="outline"
                aria-label={`Unblock ${name}`}
                disabled={unblock.isPending}
                onClick={() =>
                  void runPrivacyAction(
                    () => unblock.mutateAsync(person.username),
                    `You unblocked ${name}.`,
                  )
                }
              >
                Unblock
              </Button>
            }
          />
        );
      })}
    </ul>
  );
}
