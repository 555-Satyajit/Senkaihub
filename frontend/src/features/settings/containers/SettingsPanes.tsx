"use client";

import { useEffect, useRef, useState, type ComponentType } from "react";
import { ArrowLeft } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SettingsMenu, type SettingsMenuItem } from "../components/SettingsMenu";
import { SECTIONS, type Section } from "./settings-sections";

interface SettingsPanesProps {
  groups: { title: string; items: SettingsMenuItem<Section>[] }[];
  /** What desktop shows before a row is picked. */
  first: Section;
  /** The section a link asked for. */
  linked: string | null;
}

/** A list that opens a section below 1024 px, and both side by side from there. */
export function SettingsPanes({ groups, first, linked }: SettingsPanesProps) {
  const [picked, setPicked] = useState<string | null>(linked);
  const pickedRow = useRef<HTMLButtonElement>(null);
  const backButton = useRef<HTMLButtonElement>(null);
  const shown = groups.flatMap((group) =>
    group.items.flatMap((item) => ("section" in item ? [item.section] : [])),
  );
  // Desktop shows a section at once; below that the list stays until a row is picked.
  const open = shown.find((name) => name === picked) ?? null;
  const active = open ?? first;
  const { label, description } = SECTIONS[active];
  const Panel: ComponentType = SECTIONS[active].Panel;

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
          groups={groups}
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
