"use client";

import { useId } from "react";
import Link from "next/link";
import { Trophy } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { apexChampionHref, formatChampionTooltip } from "../model/apex-format";
import type { ApexChampion } from "../model/apex-types";

export interface ApexChampionBadgeProps {
  champion: ApexChampion;
  size?: "sm" | "md";
}

/**
 * Pure presentational badge for posts and users with Hall of Fame placements.
 * Keyboard-focusable link with accessible tooltip text; uses accent design tokens only.
 */
export function ApexChampionBadge({ champion, size = "sm" }: ApexChampionBadgeProps) {
  const descriptionId = useId();
  const tooltipText = formatChampionTooltip(champion);
  const href = apexChampionHref(champion);

  const badgeSizeClasses =
    size === "md" ? "gap-1.5 px-2.5 py-0.5 text-xs" : "gap-1 px-2 py-0.5 text-[11px]";
  const iconSizeClasses = size === "md" ? "w-3.5 h-3.5" : "w-3 h-3";

  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Link
            href={href}
            aria-describedby={descriptionId}
            className="inline-flex shrink-0 rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          />
        }
      >
        <Badge
          variant="outline"
          className={`bg-accent/15 text-accent border-accent/40 hover:bg-accent/25 transition-colors font-semibold ${badgeSizeClasses}`}
        >
          <Trophy aria-hidden="true" focusable="false" className={iconSizeClasses} />
          <span>Apex Champion</span>
        </Badge>
      </TooltipTrigger>
      <span id={descriptionId} className="sr-only">
        {tooltipText}
      </span>
      <TooltipContent role="tooltip" side="top">
        {tooltipText}
      </TooltipContent>
    </Tooltip>
  );
}
