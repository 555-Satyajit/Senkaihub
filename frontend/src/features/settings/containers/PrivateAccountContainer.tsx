"use client";

import type { ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { SettingSwitch } from "@/components/settings/setting-switch";
import { SettingsCard } from "@/components/settings/settings-card";
import { Button } from "@/components/ui/button";
import { useCurrentUser } from "@/features/auth";
import { ClanListSkeleton, ClanMessage, ClanPersonRow } from "@/features/clans";
import {
  followersKey,
  privacyErrorMessage,
  runPrivacyAction,
  useAnswerFollowRequest,
  useFollowers,
  useFollowRequests,
  useRemoveFollower,
} from "@/features/privacy";
import { useProfile, useUpdateProfile } from "@/features/profile";

type People = ReturnType<typeof useFollowers>;
type Person = NonNullable<People["data"]>["pages"][number]["items"][number];

const nameOf = (person: Person) => person.display_name || person.username;

interface PeopleCardProps {
  title: string;
  query: People;
  empty: string;
  detail: string;
  actions: (person: Person) => ReactNode;
}

function PeopleCard({ title, query, empty, detail, actions }: PeopleCardProps) {
  const people = query.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <SettingsCard title={title}>
      <div className="flex flex-col px-3.5">
        {query.isPending && <ClanListSkeleton label={`Loading ${title.toLowerCase()}`} />}
        {query.isError && (
          <ClanMessage
            title="We couldn't load this list"
            text={privacyErrorMessage(query.error)}
            onRetry={() => void query.refetch()}
          />
        )}
        {query.isSuccess && people.length === 0 && (
          <p className="py-3 text-sm text-muted-foreground">{empty}</p>
        )}
        {people.length > 0 && (
          <ul className="divide-y divide-border/30">
            {people.map((person) => (
              <ClanPersonRow
                key={person.username}
                person={person}
                detail={detail}
                actions={actions(person)}
              />
            ))}
          </ul>
        )}
        {query.hasNextPage && !query.isError && (
          <Button
            type="button"
            variant="outline"
            className="my-3 self-center"
            disabled={query.isFetchingNextPage}
            onClick={() => void query.fetchNextPage()}
          >
            {query.isFetchingNextPage ? "Loading…" : "Load more"}
          </Button>
        )}
      </div>
    </SettingsCard>
  );
}

/** "Private account" on the settings page: the switch, who waits to follow, and who follows. */
export function PrivateAccountContainer() {
  const { user } = useCurrentUser();
  const profile = useProfile(user?.username);
  const update = useUpdateProfile();
  const queryClient = useQueryClient();
  const requests = useFollowRequests();
  const followers = useFollowers();
  const answer = useAnswerFollowRequest();
  const remove = useRemoveFollower();

  if (profile.isPending) return <ClanListSkeleton label="Loading your account" />;
  if (!profile.data) {
    return (
      <ClanMessage
        title="We couldn't load your account"
        text={privacyErrorMessage(profile.error)}
        onRetry={() => void profile.refetch()}
      />
    );
  }

  const isPrivate = profile.data.is_private;
  const isShownPrivate = update.isPending ? Boolean(update.variables.is_private) : isPrivate;
  const change = async (next: boolean) => {
    if (update.isPending) return;
    await runPrivacyAction(
      () => update.mutateAsync({ is_private: next }),
      next ? "Your account is private now." : "Your account is public now.",
    );
    // Going public let everybody in who was waiting.
    await queryClient.invalidateQueries({ queryKey: followersKey });
  };
  const reply = (person: Person, accept: boolean) =>
    void runPrivacyAction(
      () => answer.mutateAsync({ username: person.username, accept }),
      accept ? `${nameOf(person)} follows you now.` : `You declined ${nameOf(person)}.`,
    );

  return (
    <div className="flex flex-col gap-5">
      <SettingsCard title="Who sees your posts">
        <SettingSwitch
          id="private-account"
          label="Private account"
          description={
            "Only followers you accept see your profile and posts. Turning it off accepts " +
            "everybody who is waiting."
          }
          isOn={isShownPrivate}
          onChange={(next) => void change(next)}
        />
      </SettingsCard>

      {isPrivate && (
        <PeopleCard
          title="Follow requests"
          query={requests}
          empty="Nobody is waiting."
          detail="Wants to follow you"
          actions={(person) => (
            <>
              <Button
                type="button"
                variant="outline"
                aria-label={`Decline ${nameOf(person)}`}
                disabled={answer.isPending}
                onClick={() => reply(person, false)}
              >
                Decline
              </Button>
              <Button
                type="button"
                aria-label={`Accept ${nameOf(person)}`}
                disabled={answer.isPending}
                onClick={() => reply(person, true)}
              >
                Accept
              </Button>
            </>
          )}
        />
      )}

      <PeopleCard
        title="Followers"
        query={followers}
        empty="Nobody follows you yet."
        detail="Follows you"
        actions={(person) => (
          <Button
            type="button"
            variant="outline"
            aria-label={`Remove ${nameOf(person)}`}
            disabled={remove.isPending}
            onClick={() =>
              void runPrivacyAction(
                () => remove.mutateAsync(person.username),
                `${nameOf(person)} no longer follows you.`,
              )
            }
          >
            Remove
          </Button>
        )}
      />
    </div>
  );
}
