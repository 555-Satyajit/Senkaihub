"use client";

import { ScrollArea, ScrollBar } from "@/components/ui/scroll-area";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { APEX_LANES } from "../model/apex-tabs";
import type { ApexCategory, ApexLane } from "../model/apex-types";

interface GalleryFiltersProps {
  categories: ApexCategory[];
  /** A category's slug, or "all". */
  category: string;
  onCategoryChange: (category: string) => void;
  lane: ApexLane;
  onLaneChange: (lane: ApexLane) => void;
}

const SELECTED = "aria-pressed:bg-foreground aria-pressed:text-background";

export function GalleryFilters({
  categories,
  category,
  onCategoryChange,
  lane,
  onLaneChange,
}: GalleryFiltersProps) {
  return (
    <div className="flex min-w-0 flex-col gap-3">
      {/* Pressing the selected item again would clear the group, so an empty value is ignored. */}
      <ToggleGroup
        aria-label="Ranking"
        variant="outline"
        spacing={0}
        value={[lane]}
        onValueChange={([next]) => {
          if (next) onLaneChange(next as ApexLane);
        }}
      >
        {APEX_LANES.map(({ value, label }) => (
          <ToggleGroupItem key={value} value={value} className={`px-3 ${SELECTED}`}>
            {label}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>

      <ScrollArea className="w-full">
        <ToggleGroup
          aria-label="Category"
          value={[category]}
          onValueChange={([next]) => {
            if (next) onCategoryChange(next);
          }}
          className="px-1 pt-1 pb-3"
        >
          {[{ slug: "all", name: "All" }, ...categories].map(({ slug, name }) => (
            <ToggleGroupItem
              key={slug}
              value={slug}
              className={`rounded-full bg-secondary px-4 text-muted-foreground ${SELECTED}`}
            >
              {name}
            </ToggleGroupItem>
          ))}
        </ToggleGroup>
        <ScrollBar orientation="horizontal" />
      </ScrollArea>
    </div>
  );
}
