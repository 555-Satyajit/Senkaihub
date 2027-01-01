"use client";

import { useState, type ComponentType } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  ChevronRight,
  History,
  MailPlus,
  Pencil,
  UserPlus,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ClanDetails } from "../model/clan";
import { clanTools, type ClanTool } from "../model/clan-tabs";
import { ClanActivityContainer } from "./ClanActivityContainer";
import { ClanApplicationsContainer } from "./ClanApplicationsContainer";
import { ClanBansContainer } from "./ClanBansContainer";
import { ClanDangerContainer } from "./ClanDangerContainer";
import { ClanInvitesContainer } from "./ClanInvitesContainer";
import { ClanProfileContainer } from "./ClanProfileContainer";

interface ToolMeta {
  label: string;
  description: string;
  icon: ComponentType<{ className?: string; "aria-hidden"?: "true" }>;
  danger?: boolean;
}

const TOOL_META: Record<ClanTool, ToolMeta> = {
  profile: {
    label: "Clan profile",
    description: "Name, motto, focus, banner, joining rules, and roles",
    icon: Pencil,
  },
  applications: {
    label: "Applications",
    description: "Review pending requests to join",
    icon: UserPlus,
  },
  invites: {
    label: "Invites",
    description: "Create and revoke invite links",
    icon: MailPlus,
  },
  bans: {
    label: "Bans",
    description: "Manage banned users",
    icon: Ban,
  },
  activity: {
    label: "Activity",
    description: "Recent moderation and setting changes",
    icon: History,
  },
  danger: {
    label: "Danger zone",
    description: "Hand over leadership or disband the clan",
    icon: AlertTriangle,
    danger: true,
  },
};

const GROUPS: { title: string; items: ClanTool[] }[] = [
  { title: "Clan", items: ["profile"] },
  { title: "Moderation", items: ["applications", "invites", "bans", "activity"] },
  { title: "Danger zone", items: ["danger"] },
];

/** Grouped clan settings hub: drill-down list on mobile, split pane on desktop. */
export function ClanToolsContainer({ clan }: { clan: ClanDetails }) {
  const tools = clanTools(clan.viewer.permissions);
  const [picked, setPicked] = useState<ClanTool | null>(null);
  // Desktop shows a default pane; mobile starts on the menu until a row is tapped.
  const validPicked = tools.find((name) => name === picked) ?? null;
  const activeTool = validPicked ?? tools[0];

  const renderPanel = (tool: ClanTool) => {
    switch (tool) {
      case "applications":
        return <ClanApplicationsContainer slug={clan.slug} />;
      case "invites":
        return <ClanInvitesContainer slug={clan.slug} />;
      case "profile":
        return <ClanProfileContainer clan={clan} />;
      case "bans":
        return <ClanBansContainer slug={clan.slug} />;
      case "activity":
        return <ClanActivityContainer slug={clan.slug} />;
      case "danger":
        return <ClanDangerContainer clan={clan} />;
    }
  };

  if (!activeTool) return null;
  const activeMeta = TOOL_META[activeTool];

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-5 pt-1 lg:grid lg:grid-cols-[270px_minmax(0,1fr)] lg:items-start lg:gap-6">
      {/* Settings Menu (hidden on mobile when a section is open) */}
      <nav
        aria-label="Clan management"
        className={`flex flex-col gap-4 ${validPicked ? "hidden lg:flex" : "flex"}`}
      >
        <div>
          <h2 className="font-heading text-xl font-black tracking-tight text-foreground">
            Manage
          </h2>
          <p className="text-xs text-muted-foreground">{clan.name} settings</p>
        </div>

        {GROUPS.map((group) => {
          const visibleItems = group.items.filter((item) => tools.includes(item));
          if (visibleItems.length === 0) return null;
          return (
            <div key={group.title} className="flex flex-col gap-1.5">
              <h3 className="px-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
                {group.title}
              </h3>
              <ul className="divide-y divide-border/40 overflow-hidden rounded-[14px] border border-border/60 bg-card">
                {visibleItems.map((name) => {
                  const meta = TOOL_META[name];
                  const Icon = meta.icon;
                  const isActive = activeTool === name;
                  return (
                    <li key={name}>
                      <button
                        type="button"
                        aria-current={isActive ? "true" : undefined}
                        onClick={() => setPicked(name)}
                        className={`flex w-full cursor-pointer items-center gap-3 px-3.5 py-3 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset ${
                          isActive
                            ? "hover:bg-secondary/40 lg:bg-secondary/70"
                            : "hover:bg-secondary/40"
                        }`}
                      >
                        <span
                          aria-hidden="true"
                          className={`flex size-9 shrink-0 items-center justify-center rounded-[10px] ${
                            meta.danger
                              ? "bg-destructive/15 text-destructive"
                              : "bg-secondary text-foreground/85"
                          }`}
                        >
                          <Icon className="size-4" />
                        </span>
                        <span className="min-w-0 flex-1">
                          <span
                            className={`block truncate text-sm font-semibold ${
                              meta.danger ? "text-destructive" : "text-foreground"
                            }`}
                          >
                            {meta.label}
                          </span>
                          <span className="block truncate text-xs text-muted-foreground">
                            {meta.description}
                          </span>
                        </span>
                        <ChevronRight
                          aria-hidden="true"
                          className="size-4 shrink-0 text-muted-foreground/70 lg:hidden"
                        />
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </nav>

      {/* Active Section Panel */}
      <div className={`min-w-0 flex-col gap-4 ${validPicked ? "flex" : "hidden lg:flex"}`}>
        <header className="flex items-center gap-2.5 border-b border-border/50 pb-3">
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label="Back to Manage"
            onClick={() => setPicked(null)}
            className="rounded-full text-muted-foreground hover:bg-secondary hover:text-foreground lg:hidden"
          >
            <ArrowLeft aria-hidden="true" className="size-4" />
          </Button>
          <div className="min-w-0">
            <h3
              className={`font-heading text-lg font-bold tracking-tight ${
                activeMeta.danger ? "text-destructive" : "text-foreground"
              }`}
            >
              {activeMeta.label}
            </h3>
            <p className="truncate text-xs text-muted-foreground">{activeMeta.description}</p>
          </div>
        </header>

        {renderPanel(activeTool)}
      </div>
    </div>
  );
}
