"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Command,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import { useSeriesSearch } from "../hooks/use-series-search";
import { seriesKindLabel, type Series } from "../model/series";

interface SeriesPickerContainerProps {
  value: Series | null;
  onValueChange: (series: Series) => void;
}

/** Finds a series by its title. */
export function SeriesPickerContainer({ value, onValueChange }: SeriesPickerContainerProps) {
  const [text, setText] = useState("");
  const { isAsked, series, hasMore, isSearching, isError, retry } = useSeriesSearch(text);
  const isEmpty = isAsked && !isSearching && !isError && series.length === 0;

  return (
    // The server has done the matching already.
    <Command shouldFilter={false} label="Find a series" className="border border-border/60">
      <CommandInput
        value={text}
        onValueChange={setText}
        maxLength={100}
        placeholder="Search by title…"
        aria-label="Find a series"
      />
      <CommandList aria-busy={isSearching} className={isSearching ? "opacity-60" : undefined}>
        {isAsked && !isError && series.length > 0 && (
          <CommandGroup>
            {series.map((item) => (
              <CommandItem
                key={item.id}
                value={String(item.id)}
                onSelect={() => onValueChange(item)}
                data-checked={value?.id === item.id}
              >
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="truncate">{item.title}</span>
                  <span className="truncate text-xs text-muted-foreground">
                    {[seriesKindLabel(item), item.title_native].filter(Boolean).join(" · ")}
                  </span>
                </span>
                {value?.id === item.id && <span className="sr-only">(chosen)</span>}
              </CommandItem>
            ))}
          </CommandGroup>
        )}
      </CommandList>
      <div role="status" className="px-2 pb-1 text-xs text-muted-foreground">
        {!isAsked && "Type a title to search."}
        {isAsked && isSearching && series.length === 0 && !isError && "Searching…"}
        {isEmpty && "No series matches that."}
        {isAsked && !isSearching && hasMore && "More match. Type more of the title to narrow it down."}
      </div>
      {isAsked && isError && (
        <div role="alert" className="flex flex-wrap items-center gap-2 px-2 pb-2 text-sm">
          The search didn’t work.
          <Button type="button" variant="outline" size="sm" onClick={retry}>
            Try again
          </Button>
        </div>
      )}
    </Command>
  );
}
