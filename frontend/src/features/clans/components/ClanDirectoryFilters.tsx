"use client";

import { useId, useState } from "react";
import { Search, SlidersHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { ClanFocus } from "../model/clan";
import { CLAN_FOCUSES, FOCUS_LABELS } from "../model/clan-labels";
import {
  countDirectoryPanelFilters,
  DIRECTORY_SORTS,
  type DirectoryFilters,
  type DirectorySort,
} from "../model/directory-filters";

interface ClanDirectoryFiltersProps {
  filters: DirectoryFilters;
  text: string;
  onSearch: (text: string) => void;
  onChange: (changes: { focus?: ClanFocus | null; sort?: DirectorySort }) => void;
  onClear: () => void;
}

/** Mobile Filters button + dialog (holds Search, Sort, and Focus without adding a second search bar on the page). */
export function ClanDirectoryFilters({
  filters,
  text,
  onSearch,
  onChange,
  onClear,
}: ClanDirectoryFiltersProps) {
  const searchId = useId();
  const sortId = useId();
  const [open, setOpen] = useState(false);
  const activeCount = countDirectoryPanelFilters(filters) + (text.trim() ? 1 : 0);
  const sortLabel = DIRECTORY_SORTS.find((item) => item.value === filters.sort)?.label ?? "Newest";

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger
        render={
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="h-9 shrink-0 gap-1.5 bg-card px-3 lg:hidden"
          />
        }
      >
        <SlidersHorizontal aria-hidden="true" className="size-4" />
        <span>Filters</span>
        {activeCount > 0 && (
          <span className="inline-flex size-5 items-center justify-center rounded-full bg-primary text-[11px] font-bold text-primary-foreground">
            {activeCount}
          </span>
        )}
      </DialogTrigger>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Filter clans</DialogTitle>
        </DialogHeader>

        <div className="flex flex-col gap-5 py-1">
          <div className="flex flex-col gap-2">
            <Label htmlFor={searchId}>Name or tag</Label>
            <div className="relative">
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
                placeholder="Filter by name or tag"
                onChange={(event) => onSearch(event.target.value)}
                className="h-10 bg-card pl-9"
              />
            </div>
          </div>

          <div className="flex flex-col gap-2">
            <Label htmlFor={sortId}>Sort by</Label>
            <Select
              value={filters.sort}
              onValueChange={(next) => {
                if (next) onChange({ sort: next as DirectorySort });
              }}
            >
              <SelectTrigger id={sortId} className="h-10 w-full bg-card">
                <SelectValue>{sortLabel}</SelectValue>
              </SelectTrigger>
              <SelectContent align="start">
                {DIRECTORY_SORTS.map(({ value, label }) => (
                  <SelectItem key={value} value={value}>
                    {label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="flex flex-col gap-2" role="group" aria-label="Focus">
            <span className="text-sm font-medium text-foreground">Focus</span>
            <div className="flex flex-wrap gap-2">
              {(["all" as const, ...CLAN_FOCUSES]).map((focus) => {
                const active = focus === "all" ? filters.focus === null : filters.focus === focus;
                return (
                  <Button
                    key={focus}
                    type="button"
                    size="sm"
                    variant={active ? "default" : "secondary"}
                    aria-pressed={active}
                    onClick={() => onChange({ focus: focus === "all" ? null : focus })}
                    className="rounded-full"
                  >
                    {focus === "all" ? "All" : FOCUS_LABELS[focus]}
                  </Button>
                );
              })}
            </div>
          </div>
        </div>

        <DialogFooter className="flex-row justify-between gap-2 sm:justify-between">
          <Button
            type="button"
            variant="ghost"
            disabled={activeCount === 0}
            onClick={() => {
              onClear();
              setOpen(false);
            }}
          >
            Reset
          </Button>
          <Button type="button" onClick={() => setOpen(false)}>
            Done
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
