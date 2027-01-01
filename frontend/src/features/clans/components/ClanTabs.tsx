"use client";

import type { ComponentType, ReactNode } from "react";
import { LayoutGrid, LibraryBig, MessageSquare, Settings, Swords, Users } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { FeatureGate } from "@/features/flags/components/FeatureGate";
import type { ClanTab } from "../model/clan-tabs";

const TABS: Record<ClanTab, { label: string; icon: ComponentType<{ className?: string; "aria-hidden"?: "true" }>; flag?: string }> = {
  feed: { label: "Feed", icon: LayoutGrid },
  vaults: { label: "Vaults", icon: LibraryBig, flag: "clans.vaults" },
  chat: { label: "Chat", icon: MessageSquare, flag: "clans.chat" },
  wars: { label: "Wars", icon: Swords, flag: "clans.wars" },
  members: { label: "Members", icon: Users },
  manage: { label: "Manage", icon: Settings },
};

interface ClanTabsProps {
  tab: ClanTab;
  onTabChange: (tab: ClanTab) => void;
  /** The ones the viewer has. */
  tabs: ClanTab[];
  /** The panels, as TabsContent. */
  children: ReactNode;
}

/** The clan page's tabs: a row above the content or, on a phone, the clan's own bottom bar. */
export function ClanTabs({ tab, onTabChange, tabs, children }: ClanTabsProps) {
  const each = (render: (name: ClanTab) => ReactNode) =>
    tabs.map((name) => {
      const { flag } = TABS[name];
      if (!flag) return render(name);
      return (
        <FeatureGate key={name} flag={flag}>
          {render(name)}
        </FeatureGate>
      );
    });

  return (
    <Tabs value={tab} onValueChange={(next) => onTabChange(next as ClanTab)} className="gap-5">
      <TabsList
        aria-label="Clan"
        className="max-md:hidden group-data-horizontal/tabs:h-10"
      >
        {each((name) => {
          const { icon: Icon, label } = TABS[name];
          return (
            <TabsTrigger key={name} value={name} className="px-4 font-bold">
              <Icon aria-hidden="true" />
              {label}
            </TabsTrigger>
          );
        })}
      </TabsList>

      {children}

      <nav
        aria-label="Clan"
        className="fixed inset-x-0 bottom-0 z-50 border-t border-border/60 bg-card pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        <div className="mx-auto flex h-16 max-w-lg items-stretch justify-around px-2">
          {each((name) => {
            const { icon: Icon, label } = TABS[name];
            const isActive = name === tab;
            return (
              <Button
                key={name}
                type="button"
                variant="ghost"
                aria-current={isActive ? "page" : undefined}
                onClick={() => onTabChange(name)}
                className={`h-full min-w-0 flex-1 flex-col gap-1 rounded-none px-1 text-xs ${
                  isActive ? "font-bold text-primary" : "text-muted-foreground"
                }`}
              >
                <Icon aria-hidden="true" className="size-5" />
                {label}
              </Button>
            );
          })}
        </div>
      </nav>
    </Tabs>
  );
}
