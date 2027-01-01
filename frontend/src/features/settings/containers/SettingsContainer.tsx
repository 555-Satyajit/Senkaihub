"use client";

import { useEffect, useRef, useState, type ComponentType } from "react";
import Link from "next/link";
import { ArrowLeft, Bell, BellRing, Moon } from "lucide-react";
import { SettingsSkeleton } from "@/components/settings/settings-skeleton";
import { Button } from "@/components/ui/button";
import { loginPath, useCurrentUser } from "@/features/auth";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import {
  NotificationGroupsContainer,
  NotificationMessage,
  PopupSettingsContainer,
  PopupTimesContainer,
  usePushAvailability,
} from "@/features/notifications";
import { SettingsMenu } from "../components/SettingsMenu";

type Section = "groups" | "popups" | "times";

interface SectionMeta {
  label: string;
  description: string;
  icon: ComponentType<{ className?: string }>;
  Panel: ComponentType;
}

const SECTIONS: Record<Section, SectionMeta> = {
  groups: {
    label: "What you get",
    description: "Comments, clans and wars",
    icon: Bell,
    Panel: NotificationGroupsContainer,
  },
  popups: {
    label: "Popups",
    description: "This device and privacy",
    icon: BellRing,
    Panel: PopupSettingsContainer,
  },
  times: {
    label: "Pause and quiet hours",
    description: "When popups may appear",
    icon: Moon,
    Panel: PopupTimesContainer,
  },
};

/** The menu. A new section needs an entry above and a place in here. */
const GROUPS: { title: string; items: Section[]; needsPush?: boolean }[] = [
  { title: "Notifications", items: ["groups"] },
  { title: "Popups", items: ["popups", "times"], needsPush: true },
];

/** A list that opens a section below 1024 px, and both side by side from there. */
export function SettingsContainer() {
  const { user, isLoading, isError, refetch } = useCurrentUser();
  const hasNotifications = useFeatureFlag("notifications");
  const push = usePushAvailability();

  if (!hasNotifications) {
    return <NotificationMessage title="Notifications are switched off right now." />;
  }
  if (!isLoading && !user && isError) {
    return <NotificationMessage title="We couldn't load your account" onRetry={() => void refetch()} />;
  }
  if (!isLoading && !user) {
    return (
      <NotificationMessage
        title="Log in to see your settings."
        action={
          <Button nativeButton={false} render={<Link href={loginPath("/settings")} />}>
            Log in
          </Button>
        }
      />
    );
  }
  if (isLoading || push.isLoading) {
    return (
      <div className="mx-auto w-full max-w-4xl pt-1">
        <SettingsSkeleton />
      </div>
    );
  }
  const groups = GROUPS.filter((group) => push.isAvailable || !group.needsPush);
  return <SettingsPanes groups={groups} />;
}

function SettingsPanes({ groups }: { groups: typeof GROUPS }) {
  const [picked, setPicked] = useState<Section | null>(null);
  const pickedRow = useRef<HTMLButtonElement>(null);
  const backButton = useRef<HTMLButtonElement>(null);
  const sections = groups.flatMap((group) => group.items);
  // Desktop shows the first section at once; below that the list stays until a row is picked.
  const open = sections.find((name) => name === picked) ?? null;
  const active = open ?? sections[0];
  const { label, description, Panel } = SECTIONS[active];

  // One of the two is hidden below 1024 px. Keyboard focus moves on to the one that is shown.
  useEffect(() => {
    const row = pickedRow.current;
    if (!row) return;
    if (!open) row.focus();
    else if (!row.checkVisibility()) backButton.current?.focus();
  }, [open]);

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-col gap-5 pt-1 lg:grid lg:grid-cols-[270px_minmax(0,1fr)] lg:items-start lg:gap-6">
      <nav aria-label="Settings" className={`flex-col gap-4 ${open ? "hidden lg:flex" : "flex"}`}>
        <div>
          <h1 className="font-heading text-xl font-black tracking-tight text-foreground">
            Settings
          </h1>
          <p className="text-xs text-muted-foreground">Your SenkaiHub account</p>
        </div>
        <SettingsMenu
          groups={groups.map(({ title, items }) => ({
            title,
            items: items.map((name) => ({ name, ...SECTIONS[name] })),
          }))}
          active={active}
          onPick={(name, row) => {
            pickedRow.current = row;
            setPicked(name);
          }}
        />
      </nav>

      <div className={`min-w-0 flex-col gap-4 ${open ? "flex" : "hidden lg:flex"}`}>
        <header className="flex items-center gap-2.5 border-b border-border/50 pb-3">
          <Button
            ref={backButton}
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label="Back to Settings"
            onClick={() => setPicked(null)}
            className="rounded-full text-muted-foreground hover:bg-secondary hover:text-foreground lg:hidden"
          >
            <ArrowLeft aria-hidden="true" className="size-4" />
          </Button>
          <div className="min-w-0">
            <h2 className="font-heading text-lg font-bold tracking-tight text-foreground">
              {label}
            </h2>
            <p className="truncate text-xs text-muted-foreground">{description}</p>
          </div>
        </header>
        <Panel />
      </div>
    </div>
  );
}
