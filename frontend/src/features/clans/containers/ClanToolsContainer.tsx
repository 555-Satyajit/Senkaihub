"use client";

import { useState } from "react";
import { ScrollArea, ScrollBar } from "@/components/ui/scroll-area";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { ClanDetails } from "../model/clan";
import { clanTools, type ClanTool } from "../model/clan-tabs";
import { ClanActivityContainer } from "./ClanActivityContainer";
import { ClanApplicationsContainer } from "./ClanApplicationsContainer";
import { ClanBansContainer } from "./ClanBansContainer";
import { ClanDangerContainer } from "./ClanDangerContainer";
import { ClanInvitesContainer } from "./ClanInvitesContainer";
import { ClanProfileContainer } from "./ClanProfileContainer";

const TOOL_LABELS: Record<ClanTool, string> = {
  applications: "Applications",
  invites: "Invites",
  profile: "Profile",
  bans: "Bans",
  activity: "Activity",
  danger: "Danger zone",
};

/** The management tools the viewer's permissions allow, each on its own tab. */
export function ClanToolsContainer({ clan }: { clan: ClanDetails }) {
  const tools = clanTools(clan.viewer.permissions);
  const [picked, setPicked] = useState<ClanTool | null>(null);
  // A tool can go away while it is open, for example after handing over the clan.
  const tool = tools.find((name) => name === picked) ?? tools[0];

  return (
    <Tabs value={tool} onValueChange={(next) => setPicked(next as ClanTool)} className="gap-4">
      <ScrollArea className="w-full">
        <TabsList aria-label="Clan management" variant="line" className="mb-2">
          {tools.map((name) => (
            <TabsTrigger key={name} value={name} className="px-3">
              {TOOL_LABELS[name]}
            </TabsTrigger>
          ))}
        </TabsList>
        <ScrollBar orientation="horizontal" />
      </ScrollArea>
      <TabsContent value="applications">
        <ClanApplicationsContainer slug={clan.slug} />
      </TabsContent>
      <TabsContent value="invites">
        <ClanInvitesContainer slug={clan.slug} />
      </TabsContent>
      <TabsContent value="profile">
        <ClanProfileContainer clan={clan} />
      </TabsContent>
      <TabsContent value="bans">
        <ClanBansContainer slug={clan.slug} />
      </TabsContent>
      <TabsContent value="activity">
        <ClanActivityContainer slug={clan.slug} />
      </TabsContent>
      <TabsContent value="danger">
        <ClanDangerContainer clan={clan} />
      </TabsContent>
    </Tabs>
  );
}
