"use client";

import { useId, useState } from "react";
import Image from "next/image";
import { Check, RefreshCw } from "lucide-react";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { ScrollArea } from "@/components/ui/scroll-area";
import { avatarLabel, avatarPage, nextAvatarOffset } from "../model/avatars";

interface AvatarPickerProps {
  value: string;
  onChange: (url: string) => void;
  username: string;
  showPreview?: boolean;
}

export function AvatarPicker({ value, onChange, username, showPreview = true }: AvatarPickerProps) {
  const legendId = useId();
  const [offset, setOffset] = useState(0);
  const options = avatarPage(offset);

  return (
    <fieldset className="flex flex-col gap-3">
      <legend id={legendId} className="sr-only">
        Choose avatar
      </legend>
      <div className="flex items-center justify-between">
        <span aria-hidden="true" className="text-xs font-semibold text-foreground uppercase tracking-wider">
          Choose avatar
        </span>
        <button
          type="button"
          onClick={() => setOffset((current) => nextAvatarOffset(current))}
          className="min-h-11 px-2 -mr-2 text-xs text-muted-foreground hover:text-foreground flex items-center gap-1.5 transition-colors rounded-md focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <RefreshCw aria-hidden="true" className="size-3.5" />
          More avatars
        </button>
      </div>

      {showPreview && (
        <div className="flex items-center gap-4 p-3 rounded-2xl bg-muted/40 border border-border/60">
          <div className="relative size-16 rounded-2xl bg-secondary/80 border-2 border-primary overflow-hidden shrink-0 shadow-md">
            <Image src={value} alt="" fill sizes="64px" className="object-cover p-1" />
          </div>
          <div className="flex flex-col gap-1 min-w-0">
            <span className="text-sm font-bold text-foreground truncate">@{username || "username"}</span>
            <span className="text-xs text-muted-foreground">
              This is how clanmates will see you.
            </span>
          </div>
        </div>
      )}

      <ScrollArea className="h-44 w-full rounded-2xl border border-border/60 bg-muted/20 p-2.5">
        <RadioGroup
          aria-labelledby={legendId}
          value={value}
          onValueChange={(next) => onChange(String(next))}
          className="grid grid-cols-4 gap-2.5"
        >
          {options.map((url) => (
            <label
              key={url}
              className="relative aspect-square rounded-xl border border-border/60 bg-secondary/60 p-1.5 cursor-pointer transition-all hover:bg-secondary hover:border-border has-data-checked:border-primary has-data-checked:ring-2 has-data-checked:ring-primary/40 has-data-checked:bg-secondary has-focus-visible:ring-3 has-focus-visible:ring-ring/50"
            >
              <span className="relative block size-full">
                <Image src={url} alt="" fill sizes="96px" className="object-contain" />
              </span>
              {/* The radio stays focusable for keyboard and screen readers; the checkmark is the visual cue. */}
              <RadioGroupItem value={url} aria-label={avatarLabel(url)} className="sr-only" />
              {value === url && (
                <span
                  aria-hidden="true"
                  className="absolute top-1 right-1 size-4 rounded-full bg-primary text-primary-foreground flex items-center justify-center shadow-sm"
                >
                  <Check className="size-2.5 stroke-3" />
                </span>
              )}
            </label>
          ))}
        </RadioGroup>
      </ScrollArea>
    </fieldset>
  );
}
