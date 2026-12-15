"use client";

import Link from "next/link";
import { Palette } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

/**
 * Small presentational badge linking feed posts that are ranked in The Apex Art Gallery.
 * Keyboard-focusable link with accessible tooltip text; uses accent design tokens only.
 */
export function ApexGalleryBadge() {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Link
            href="/apex?tab=gallery"
            className="inline-flex rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          />
        }
      >
        <Badge
          variant="outline"
          className="bg-accent/15 text-accent border-accent/30 hover:bg-accent/25 transition-colors gap-1 px-2 py-0.5 text-[11px] font-semibold"
        >
          <Palette aria-hidden="true" focusable="false" className="w-3 h-3" />
          <span>Apex Gallery</span>
        </Badge>
      </TooltipTrigger>
      <TooltipContent role="tooltip" side="top">
        Ranked in The Apex Art Gallery
      </TooltipContent>
    </Tooltip>
  );
}
