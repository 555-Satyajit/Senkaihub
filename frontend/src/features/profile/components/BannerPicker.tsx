"use client";

import { useId } from "react";
import Image from "next/image";
import { Check } from "lucide-react";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { BANNER_OPTIONS, DEFAULT_BANNER_URL, bannerLabel } from "../model/banners";

interface BannerPickerProps {
  value: string;
  onChange: (url: string) => void;
  invalid?: boolean;
  describedBy?: string;
}

export function BannerPicker({ value, onChange, invalid = false, describedBy }: BannerPickerProps) {
  const legendId = useId();

  return (
    <fieldset className="flex flex-col gap-2">
      <legend id={legendId} className="text-xs font-bold text-muted-foreground uppercase tracking-wider mb-2">
        Banner Cover
      </legend>
      <RadioGroup
        aria-labelledby={legendId}
        aria-describedby={describedBy}
        aria-invalid={invalid}
        value={value}
        onValueChange={(next) => onChange(String(next))}
        className="grid grid-cols-3 gap-2"
      >
        {BANNER_OPTIONS.map((url) => (
          <label
            key={url || "default"}
            className="relative aspect-[4/1] rounded-md overflow-hidden border border-border/60 bg-secondary cursor-pointer transition-all hover:border-border has-data-checked:border-primary has-data-checked:ring-2 has-data-checked:ring-primary/40 has-focus-visible:ring-3 has-focus-visible:ring-ring/50"
          >
            {url === DEFAULT_BANNER_URL ? (
              <span
                aria-hidden="true"
                className="absolute inset-0 bg-gradient-to-br from-primary/35 via-secondary to-accent/25"
              />
            ) : (
              <Image src={url} alt="" fill sizes="160px" className="object-cover" />
            )}
            {/* The radio stays focusable for keyboard and screen readers; the checkmark is the visual cue. */}
            <RadioGroupItem value={url} aria-label={bannerLabel(url)} className="sr-only" />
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
    </fieldset>
  );
}
