"use client";

import { useId } from "react";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";

interface ApexGallerySwitchProps {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  disabled?: boolean;
  /** Why it can't be switched on. Shown instead of what the gallery is. */
  blockedReason?: string;
}

export function ApexGallerySwitch({
  checked,
  onCheckedChange,
  disabled = false,
  blockedReason,
}: ApexGallerySwitchProps) {
  const switchId = useId();
  const descriptionId = useId();

  return (
    <div className="flex items-start justify-between gap-4 rounded-lg border border-border/50 bg-secondary/25 px-4 py-3 animate-in fade-in-50 duration-200">
      <div className="flex flex-col gap-1 min-w-0">
        <Label
          htmlFor={switchId}
          className="text-sm font-medium text-foreground cursor-pointer"
        >
          Enter the Apex Gallery
        </Label>
        <p id={descriptionId} className="text-xs text-muted-foreground leading-relaxed">
          {blockedReason ??
            "Your artwork can be ranked in The Apex Gallery and featured to the community."}
        </p>
      </div>
      <Switch
        id={switchId}
        name="include_in_gallery"
        checked={checked && !blockedReason}
        onCheckedChange={onCheckedChange}
        disabled={disabled || blockedReason !== undefined}
        aria-describedby={descriptionId}
        className="mt-0.5 shrink-0 cursor-pointer"
      />
    </div>
  );
}
