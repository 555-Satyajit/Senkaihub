"use client";

import type { ComponentType, ReactNode } from "react";
import { LayoutGrid, LibraryBig, MessageSquare, Settings, Swords, Users } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { FeatureGate } from "@/features/flags/components/FeatureGate";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import type { ClanTab } from "../model/clan-tabs";

const TABS: Record<
  ClanTab,
  { label: string; icon: ComponentType<{ className?: string; "aria-hidden"?: "true" }>; flag?: string }
> = {
  feed: { label: "Feed", icon: LayoutGrid },
  vaults: { label: "Vaults", icon: LibraryBig, flag: "clans.vaults" },
  chat: { label: "Chat", icon: MessageSquare, flag: "clans.chat" },
  wars: { label: "Wars", icon: Swords, flag: "clans.wars" },
  members: { label: "Members", icon: Users },
  manage: { label: "Manage", icon: Settings },
};

interface ClanBottomNavProps {
  tab: ClanTab;
  onTabChange: (tab: ClanTab) => void;
  /** The ones the viewer has. */
  tabs: ClanTab[];
}

/** The clan's mobile bottom bar, matching the global cutout nav style. */
export function ClanBottomNav({ tab, onTabChange, tabs }: ClanBottomNavProps) {
  const vaultsOn = useFeatureFlag("clans.vaults");
  const chatOn = useFeatureFlag("clans.chat");
  const warsOn = useFeatureFlag("clans.wars");

  const visibleTabs = tabs.filter((name) => {
    if (name === "vaults") return vaultsOn;
    if (name === "chat") return chatOn;
    if (name === "wars") return warsOn;
    return true;
  });

  return (
    <nav
      aria-label="Clan"
      className="fixed inset-x-0 bottom-0 z-50 border-t border-border/60 bg-card pb-[env(safe-area-inset-bottom)] shadow-[0_-8px_30px_var(--background)] md:hidden"
    >
      <div className="relative mx-auto flex h-[68px] max-w-lg items-center justify-around px-1">
        {visibleTabs.map((name, index) => {
          const { icon: Icon, label } = TABS[name];
          const isActive = name === tab;
          const isFirst = index === 0;
          const isLast = index === visibleTabs.length - 1;

          if (isActive) {
            return (
              <div
                key={name}
                className="relative -top-3.5 flex flex-1 flex-col items-center justify-center select-none"
              >
                {!isFirst && (
                  <div
                    className="pointer-events-none absolute top-3.5 -left-3.5 h-3.5 w-3.5 overflow-hidden"
                    aria-hidden="true"
                  >
                    <div className="h-full w-full rounded-tr-xl bg-card shadow-[-4px_-4px_0_4px_var(--background)]" />
                  </div>
                )}

                <div className="flex size-14 items-center justify-center rounded-full border-4 border-card bg-background shadow-lg">
                  <Button
                    type="button"
                    aria-label={label}
                    aria-current="page"
                    onClick={() => onTabChange(name)}
                    style={{ background: "var(--gradient-btn)" }}
                    className="size-11 rounded-full border-0 p-0 text-primary-foreground shadow-lg shadow-primary/40 transition-transform active:scale-95"
                  >
                    <Icon aria-hidden="true" className="size-5 stroke-[2.4]" />
                  </Button>
                </div>

                {!isLast && (
                  <div
                    className="pointer-events-none absolute top-3.5 -right-3.5 h-3.5 w-3.5 overflow-hidden"
                    aria-hidden="true"
                  >
                    <div className="h-full w-full rounded-tl-xl bg-card shadow-[4px_-4px_0_4px_var(--background)]" />
                  </div>
                )}

                <span className="mt-0.5 text-[10px] font-bold tracking-tight text-foreground">
                  {label}
                </span>
              </div>
            );
          }

          return (
            <button
              key={name}
              type="button"
              aria-label={label}
              onClick={() => onTabChange(name)}
              className="flex flex-1 cursor-pointer flex-col items-center justify-center py-2 text-muted-foreground transition-all select-none hover:text-foreground active:scale-95"
            >
              <div className="flex h-7 w-10 items-center justify-center">
                <Icon aria-hidden="true" className="size-5 stroke-[1.9]" />
              </div>
              <span className="mt-0.5 text-[10px] font-medium tracking-tight text-muted-foreground">
                {label}
              </span>
            </button>
          );
        })}
      </div>
    </nav>
  );
}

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

      <ClanBottomNav tab={tab} onTabChange={onTabChange} tabs={tabs} />
    </Tabs>
  );
}
