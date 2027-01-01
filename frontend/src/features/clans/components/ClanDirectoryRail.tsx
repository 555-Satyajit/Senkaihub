"use client";

import { useId } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { ClanCardData, ClanFocus } from "../model/clan";
import { CLAN_FOCUSES, FOCUS_LABELS, memberCountLabel } from "../model/clan-labels";
import {
  DIRECTORY_SORTS,
  type DirectoryFilters,
  type DirectorySort,
} from "../model/directory-filters";
import { ClanCrest } from "./ClanCrest";

interface ClanDirectoryRailProps {
  myClan: ClanCardData | null;
  filters: DirectoryFilters;
  onChange: (changes: { focus?: ClanFocus | null; sort?: DirectorySort }) => void;
}

/** Desktop right-hand rail holding Your clan, Sort, and Focus filters. */
export function ClanDirectoryRail({ myClan, filters, onChange }: ClanDirectoryRailProps) {
  const sortId = useId();
  const sortLabel = DIRECTORY_SORTS.find((item) => item.value === filters.sort)?.label ?? "Newest";

  return (
    <aside aria-label="Clan directory filters" className="hidden lg:flex lg:flex-col lg:gap-5">
      {myClan && (
        <section
          aria-labelledby="your-clan-rail"
          className="flex flex-col gap-2.5 rounded-lg border border-border/60 bg-card p-3.5"
        >
          <h2
            id="your-clan-rail"
            className="text-[11px] font-bold tracking-wider text-accent uppercase"
          >
            Your clan
          </h2>
          <Link
            href={`/clan/${myClan.slug}`}
            className="group flex items-center gap-2.5 rounded-md outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            <ClanCrest
              clan={myClan}
              size={36}
              className="size-9 bg-secondary text-xs"
            />
            <div className="min-w-0">
              <p className="truncate text-sm font-bold text-foreground group-hover:text-primary">
                {myClan.name}
              </p>
              <p className="text-xs text-muted-foreground">{memberCountLabel(myClan)}</p>
            </div>
          </Link>
        </section>
      )}

      <div className="flex flex-col gap-2">
        <Label
          htmlFor={sortId}
          className="px-2 text-[11px] font-bold tracking-wider text-muted-foreground uppercase"
        >
          Sort
        </Label>
        <Select
          value={filters.sort}
          onValueChange={(next) => {
            if (next) onChange({ sort: next as DirectorySort });
          }}
        >
          <SelectTrigger id={sortId} className="h-9 w-full bg-card">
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

      <div className="flex flex-col gap-1" role="group" aria-label="Focus">
        <span className="px-2 pb-1 text-[11px] font-bold tracking-wider text-muted-foreground uppercase">
          Focus
        </span>
        {(["all" as const, ...CLAN_FOCUSES]).map((focus) => {
          const active = focus === "all" ? filters.focus === null : filters.focus === focus;
          return (
            <Button
              key={focus}
              type="button"
              variant={active ? "secondary" : "ghost"}
              size="sm"
              aria-pressed={active}
              onClick={() => onChange({ focus: focus === "all" ? null : focus })}
              className={`w-full justify-start ${
                active ? "font-semibold text-foreground" : "text-muted-foreground"
              }`}
            >
              {focus === "all" ? "All" : FOCUS_LABELS[focus]}
            </Button>
          );
        })}
      </div>
    </aside>
  );
}
