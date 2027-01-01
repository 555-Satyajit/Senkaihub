"use client";

import { useId } from "react";
import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ScrollArea, ScrollBar } from "@/components/ui/scroll-area";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import type { ClanFocus } from "../model/clan";
import { CLAN_FOCUSES, FOCUS_LABELS } from "../model/clan-labels";
import {
  DIRECTORY_SORTS,
  type DirectoryFilters,
  type DirectorySort,
} from "../model/directory-filters";

interface ClanDirectoryFiltersProps {
  filters: DirectoryFilters;
  text: string;
  onSearch: (text: string) => void;
  onChange: (changes: { focus?: ClanFocus | null; sort?: DirectorySort }) => void;
}

const SELECTED = "aria-pressed:bg-foreground aria-pressed:text-background";

/** Pressing the selected item again would clear a group, so an empty value is ignored. */
export function ClanDirectoryFilters({
  filters,
  text,
  onSearch,
  onChange,
}: ClanDirectoryFiltersProps) {
  const searchId = useId();
  return (
    <search className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative min-w-0 flex-1">
          <Label htmlFor={searchId} className="sr-only">
            Search clans by name or tag
          </Label>
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground"
          />
          <Input
            id={searchId}
            type="search"
            name="q"
            value={text}
            maxLength={100}
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            enterKeyHint="search"
            placeholder="Search by name or tag"
            onChange={(event) => onSearch(event.target.value)}
            className="h-10 bg-card pl-9"
          />
        </div>
        <ToggleGroup
          aria-label="Sort clans"
          variant="outline"
          spacing={0}
          value={[filters.sort]}
          onValueChange={([next]) => {
            if (next) onChange({ sort: next as DirectorySort });
          }}
        >
          {DIRECTORY_SORTS.map(({ value, label }) => (
            <ToggleGroupItem key={value} value={value} className={`h-10 px-3 ${SELECTED}`}>
              {label}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
      </div>

      <ScrollArea className="w-full">
        <ToggleGroup
          aria-label="Focus"
          value={[filters.focus ?? "all"]}
          onValueChange={([next]) => {
            if (next) onChange({ focus: next === "all" ? null : (next as ClanFocus) });
          }}
          className="px-1 pt-1 pb-3"
        >
          {["all" as const, ...CLAN_FOCUSES].map((focus) => (
            <ToggleGroupItem
              key={focus}
              value={focus}
              className={`rounded-full bg-secondary px-4 text-muted-foreground ${SELECTED}`}
            >
              {focus === "all" ? "All" : FOCUS_LABELS[focus]}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
        <ScrollBar orientation="horizontal" />
      </ScrollArea>
    </search>
  );
}
