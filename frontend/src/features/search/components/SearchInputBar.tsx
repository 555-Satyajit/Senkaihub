"use client";

import type { Ref } from "react";
import { ArrowLeft, Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface SearchInputBarProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (value: string) => void;
  onClear: () => void;
  onBack?: () => void;
  placeholder?: string;
  inputRef?: Ref<HTMLInputElement>;
  autoFocus?: boolean;
}

/** Instagram-style top search bar with optional mobile back button and clear control. */
export function SearchInputBar({
  value,
  onChange,
  onSubmit,
  onClear,
  onBack,
  placeholder = "Search clans, series, posts, people",
  inputRef,
  autoFocus = false,
}: SearchInputBarProps) {
  return (
    <form
      role="search"
      aria-label="Global search"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit(value);
      }}
      className="flex min-w-0 items-center gap-2"
    >
      {onBack && (
        <Button
          type="button"
          variant="ghost"
          size="icon"
          aria-label="Go back"
          onClick={onBack}
          className="size-9 shrink-0 rounded-full text-foreground md:hidden"
        >
          <ArrowLeft aria-hidden="true" className="size-5" />
        </Button>
      )}
      <div className="relative min-w-0 flex-1">
        <Search
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground"
        />
        <Input
          ref={inputRef}
          type="search"
          value={value}
          autoFocus={autoFocus}
          aria-label="Search clans, series, posts, and people"
          placeholder={placeholder}
          onChange={(event) => onChange(event.target.value)}
          className="h-10 w-full rounded-[12px] border-border/50 bg-secondary/50 pr-9 pl-10 text-sm text-foreground placeholder:text-muted-foreground hover:bg-secondary/70 focus-visible:bg-secondary md:h-11"
        />
        {value.length > 0 && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Clear search"
            onClick={onClear}
            className="absolute top-1/2 right-1 size-7 -translate-y-1/2 rounded-full text-muted-foreground hover:text-foreground"
          >
            <X aria-hidden="true" className="size-4" />
          </Button>
        )}
      </div>
    </form>
  );
}
