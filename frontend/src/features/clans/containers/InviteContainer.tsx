"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { loginPath, useCurrentUser } from "@/features/auth";
import { ClanCrest } from "../components/ClanCrest";
import { ClanMembershipError } from "../components/ClanMembershipError";
import { ClanMessage } from "../components/ClanMessage";
import { runClanAction } from "../hooks/use-clan-actions";
import { useAcceptInvite, useDeclineInvite, useInvite } from "../hooks/use-clan-invites";
import { useMyClan } from "../hooks/use-clans";
import { clanErrorCode } from "../model/clan-errors";
import { FOCUS_LABELS, memberCountLabel } from "../model/clan-labels";
import { inviteState } from "../model/invite-state";

const ABOUT_YOU = { already_in_clan: "You're already in a clan. Leave it first." };

/** The page behind an invite link: the clan, and joining it. */
export function InviteContainer({ code }: { code: string }) {
  const router = useRouter();
  const { user } = useCurrentUser();
  const mine = useMyClan();
  const query = useInvite(code);
  const accept = useAcceptInvite(code);
  const decline = useDeclineInvite(code);

  if (query.isPending) {
    return (
      <div role="status" aria-label="Loading the invite">
        <Skeleton className="h-64 w-full rounded-2xl" />
      </div>
    );
  }
  if (!query.data) {
    return clanErrorCode(query.error) === "invite_not_found" ? (
      <ClanMessage
        title="This invite doesn't exist"
        text="Check that you have the whole link, or ask for a new one. The clan may also be gone."
        action={<ClansLink />}
      />
    ) : (
      <ClanMessage title="We couldn't load the invite" onRetry={() => void query.refetch()} />
    );
  }

  const invite = query.data;
  const { clan } = invite;
  const isBusy = accept.isPending || decline.isPending;
  const openClan = (
    <Button size="lg" nativeButton={false} render={<Link href={`/clan/${clan.slug}`} />}>
      Open the clan
    </Button>
  );

  const join = () =>
    runClanAction(
      async () => {
        await accept.mutateAsync();
        router.push(`/clan/${clan.slug}`);
      },
      `Welcome to ${clan.name}!`,
      ABOUT_YOU,
    );
  const turnDown = () =>
    runClanAction(async () => {
      await decline.mutateAsync();
      router.push("/clans");
    }, "Invite declined.");

  const answer = (): ReactNode => {
    switch (inviteState(invite, { isSignedIn: Boolean(user), isKnown: mine.isKnown, clan: mine.clan })) {
      case "loading":
        return mine.isError ? (
          <ClanMembershipError onRetry={mine.retry} />
        ) : (
          <Skeleton className="h-9 w-28 rounded-lg" />
        );
      case "member":
        return <Answer text="You're a member of this clan.">{openClan}</Answer>;
      case "expired":
        return (
          <Answer text="This invite no longer works: it expired, was used up or was withdrawn. Ask for a new one.">
            {openClan}
          </Answer>
        );
      case "not_yours":
        return <Answer text="This invite is for somebody else.">{openClan}</Answer>;
      case "sign_in":
        return (
          <Answer text="Log in or sign up to join. You'll come back here.">
            <Button
              size="lg"
              nativeButton={false}
              render={<Link href={loginPath(`/invite/${encodeURIComponent(code)}`)} />}
            >
              Log in to join
            </Button>
          </Answer>
        );
      case "other_clan":
        return (
          <Answer text={`You're in ${mine.clan?.name}. Leave it first to join ${clan.name}.`}>
            <Button
              size="lg"
              variant="outline"
              nativeButton={false}
              render={<Link href={`/clan/${mine.clan?.slug}`} />}
            >
              Go to your clan
            </Button>
          </Answer>
        );
      case "can_join":
        return (
          <div className="flex flex-wrap justify-center gap-2">
            <Button size="lg" disabled={isBusy} onClick={() => void join()}>
              {accept.isPending ? "Joining…" : `Join ${clan.name}`}
            </Button>
            {invite.is_direct && (
              <Button
                size="lg"
                variant="outline"
                disabled={isBusy}
                onClick={() => void turnDown()}
              >
                Decline
              </Button>
            )}
          </div>
        );
    }
  };

  return (
    <section className="flex flex-col items-center gap-4 rounded-2xl border border-border/50 bg-card px-4 py-8 text-center">
      <p className="text-sm text-muted-foreground">You’re invited to join</p>
      <ClanCrest clan={clan} size={80} className="size-20 rounded-2xl text-xl" preload />
      <div className="flex max-w-full flex-col gap-1">
        <h1 className="font-heading text-2xl font-black break-words text-foreground">
          {clan.name} <span className="text-muted-foreground">[{clan.tag}]</span>
        </h1>
        {clan.motto && <p className="text-sm break-words text-muted-foreground">{clan.motto}</p>}
        <p className="text-xs text-muted-foreground">
          {FOCUS_LABELS[clan.focus]} · {memberCountLabel(clan)}
        </p>
      </div>
      {answer()}
    </section>
  );
}

function Answer({ text, children }: { text: string; children: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3">
      <p className="max-w-prose text-sm text-foreground">{text}</p>
      {children}
    </div>
  );
}

function ClansLink() {
  return (
    <Button variant="outline" nativeButton={false} render={<Link href="/clans" />}>
      Browse clans
    </Button>
  );
}
