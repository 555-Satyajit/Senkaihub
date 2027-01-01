"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { TabsContent } from "@/components/ui/tabs";
import { FeatureGate } from "@/features/flags/components/FeatureGate";
import { ApiRequestError } from "@/lib/api/errors";
import { ClanHeader } from "../components/ClanHeader";
import { ClanInfoDialog } from "../components/ClanInfoDialog";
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
  const canPost = isMember && !clan.is_suspended;
  const activeTab = parseClanTab(tabParam, { isMember, canManage });
  const tabs = clanTabs({ isMember, canManage });
  const createHref = `/create-post?clan=${encodeURIComponent(clan.slug)}`;
  return (
    <div className="mx-auto flex w-full max-w-4xl min-w-0 flex-col gap-4">
      {activeTab === "feed" && (
        <ClanHeader
          clan={clan}
          menu={
            <ClanPageMenuContainer
              slug={slug}
              clan={clan}
              triggerClassName="rounded-full bg-background/75 backdrop-blur-xs hover:bg-background/95"
            />
          }
          moreTrigger={<ClanInfoDialog clan={clan} />}
          action={!isMember ? <ClanMembershipContainer clan={clan} /> : undefined}
        />
      )}
      {clan.is_suspended && <ClanSuspendedNotice isLeader={clan.viewer.role === "leader"} />}

      <ClanTabs
        tab={activeTab}
        onTabChange={(tab) => window.history.replaceState(null, "", clanTabHref(slug, tab))}
        tabs={tabs}
      >
        <TabsContent value="feed" className="border-t border-border/60">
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

      {canPost && activeTab === "feed" && (
        <>
          <Button
            size="icon-lg"
            nativeButton={false}
            render={<Link href={createHref} />}
            aria-label="Create post"
            className="fixed right-4 bottom-[calc(5rem+env(safe-area-inset-bottom,0px))] z-30 size-12 rounded-full shadow-lg shadow-primary/30 md:hidden"
          >
            <Plus aria-hidden="true" className="size-5" />
          </Button>
          <Button
            size="lg"
            nativeButton={false}
            render={<Link href={createHref} />}
            className="fixed right-6 bottom-6 z-30 hidden rounded-full px-4 shadow-lg shadow-primary/30 md:inline-flex"
          >
            <Plus aria-hidden="true" />
            Post
          </Button>
        </>
      )}
    </div>
  );
}
