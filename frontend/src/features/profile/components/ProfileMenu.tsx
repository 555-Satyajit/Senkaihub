"use client";

import type { RefObject } from "react";
import { MoreHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

interface ProfileMenuProps {
  /** Whose profile it is. */
  name: string;
  triggerRef: RefObject<HTMLButtonElement | null>;
  onReport: () => void;
  onBlock: () => void;
}

/** What else can be done about somebody, next to Follow and Message. */
export function ProfileMenu({ name, triggerRef, onReport, onBlock }: ProfileMenuProps) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            ref={triggerRef}
            type="button"
            variant="outline"
            size="icon"
            aria-label={`More about ${name}`}
            className="size-[38px] rounded-full border border-border/80 bg-card hover:bg-secondary"
          />
        }
      >
        <MoreHorizontal aria-hidden="true" className="size-4" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-48">
        <DropdownMenuItem onClick={onReport}>Report</DropdownMenuItem>
        <DropdownMenuItem variant="destructive" onClick={onBlock}>
          Block
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
