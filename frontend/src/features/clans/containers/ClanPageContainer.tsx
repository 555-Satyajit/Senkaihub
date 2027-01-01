"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { TabsContent } from "@/components/ui/tabs";
import { FeatureGate } from "@/features/flags/components/FeatureGate";
import { ApiRequestError } from "@/lib/api/errors";
import { ClanHeader } from "../components/ClanHeader";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { ClanSuspendedNotice } from "../components/ClanSuspendedNotice";
import { ClanTabs } from "../components/ClanTabs";
import { useClan } from "../hooks/use-clans";
import type { ClanDetails } from "../model/clan";
import { clanErrorMessage } from "../model/clan-errors";
import { clanTabHref, clanTabs, clanTools, parseClanTab } from "../model/clan-tabs";
import { ClanChatContainer } from "./ClanChatContainer";
import { ClanFeedContainer } from "./ClanFeedContainer";
import { ClanMembershipContainer } from "./ClanMembershipContainer";
import { ClanMembersContainer } from "./ClanMembersContainer";
import { ClanPageMenuContainer } from "./ClanPageMenuContainer";
import { ClanToolsContainer } from "./ClanToolsContainer";
import { ClanVaultsContainer } from "./ClanVaultsContainer";

interface ClanPageContainerProps {
  slug: string;
  /** From the server; missing when the API didn't answer it. */
  initialClan?: ClanDetails;
  /** The Wars tab. The page passes it in, because the wars feature builds on this one. */
  wars: ReactNode;
}

export function ClanPageContainer({ slug, initialClan, wars }: ClanPageContainerProps) {
  const tabParam = useSearchParams().get("tab");
  const { data: clan, error, isPending, refetch } = useClan(slug, initialClan);
  // It was there when the page opened, and has been disbanded or suspended since.
  const isGone = error instanceof ApiRequestError && error.status === 404;

  if (isPending) return <ClanListSkeleton label="Loading clan" />;
  if (isGone) {
    return (
      <ClanMessage
        title="This clan is gone"
        text="It no longer exists, or you can't open it any more."
        action={
          <Button variant="outline" nativeButton={false} render={<Link href="/clans" />}>
            Browse clans
          </Button>
        }
      />
    );
  }
  if (!clan) {
    return (
      <ClanMessage
        title="We couldn't load this clan"
        text={clanErrorMessage(error)}
        onRetry={() => void refetch()}
      />
    );
  }

  const canManage = clanTools(clan.viewer.permissions).length > 0;
  const isMember = clan.viewer.role !== null;
  const tabs = clanTabs({ isMember, canManage });
  return (
    <div className="flex min-w-0 flex-col gap-5">
      <Button
        variant="ghost"
        size="sm"
        nativeButton={false}
        render={<Link href="/clans" />}
        className="-mb-2 self-start"
      >
        <ArrowLeft aria-hidden="true" />
        All clans
      </Button>

      <ClanHeader
        clan={clan}
        action={
          <div className="flex flex-wrap items-center gap-2">
            <ClanMembershipContainer clan={clan} />
            <ClanPageMenuContainer slug={slug} />
          </div>
        }
      />
      {clan.is_suspended && <ClanSuspendedNotice isLeader={clan.viewer.role === "leader"} />}

      <ClanTabs
        tab={parseClanTab(tabParam, { isMember, canManage })}
        onTabChange={(tab) => window.history.replaceState(null, "", clanTabHref(slug, tab))}
        tabs={tabs}
      >
        <TabsContent value="feed" className="flex flex-col gap-5">
          {clan.description && (
            <section aria-labelledby="clan-about" className="flex flex-col gap-1.5">
              <h2 id="clan-about" className="font-heading text-sm font-bold text-foreground">
                About
              </h2>
              <p className="max-w-prose text-sm break-words whitespace-pre-line text-muted-foreground">
                {clan.description}
              </p>
            </section>
          )}
          <ClanFeedContainer key={clan.viewer.role ?? "outsider"} clan={clan} />
        </TabsContent>
        {isMember && (
          <TabsContent value="vaults">
            <FeatureGate
              flag="clans.vaults"
              fallback={<ClanMessage title="Spoiler vaults aren't available" />}
            >
              <ClanVaultsContainer clan={clan} />
            </FeatureGate>
          </TabsContent>
        )}
        {isMember && (
          <TabsContent value="chat">
            <FeatureGate
              flag="clans.chat"
              fallback={<ClanMessage title="Clan chat isn't available" />}
            >
              <ClanChatContainer clan={clan} />
            </FeatureGate>
          </TabsContent>
        )}
        <TabsContent value="wars">
          <FeatureGate flag="clans.wars" fallback={<ClanMessage title="Clan wars aren't available" />}>
            {wars}
          </FeatureGate>
        </TabsContent>
        <TabsContent value="members">
          <ClanMembersContainer clan={clan} />
        </TabsContent>
        {canManage && (
          <TabsContent value="manage">
            <ClanToolsContainer clan={clan} />
          </TabsContent>
        )}
      </ClanTabs>
    </div>
  );
}
