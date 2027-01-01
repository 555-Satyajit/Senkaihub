"use client";

import Link from "next/link";
import { ChevronDown, LogOut } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { JoinState } from "../model/join-state";

interface ClanMembershipButtonProps {
  state: JoinState;
  /** What the clan calls the viewer's role. */
  roleTitle: string;
  signInHref: string;
  isBusy: boolean;
  onJoin: () => void;
  onApply: () => void;
  onCancel: () => void;
  onLeave: () => void;
}

const CLOSED = {
  invite_only: "Invite only",
  full: "Full",
  in_other_clan: "Leave your clan first",
} as const;

/** Joining, applying, waiting or leaving: one control for each state in the model. */
export function ClanMembershipButton({
  state,
  roleTitle,
  signInHref,
  isBusy,
  onJoin,
  onApply,
  onCancel,
  onLeave,
}: ClanMembershipButtonProps) {
  switch (state) {
    case "sign_in":
      return (
        <Button size="lg" nativeButton={false} render={<Link href={signInHref} />}>
          Sign in to join
        </Button>
      );
    case "join":
      return (
        <Button type="button" size="lg" disabled={isBusy} onClick={onJoin}>
          {isBusy ? "Joining…" : "Join"}
        </Button>
      );
    case "apply":
      return (
        <Button type="button" size="lg" disabled={isBusy} onClick={onApply}>
          Apply
        </Button>
      );
    case "pending":
      return (
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-muted-foreground">Pending</span>
          <Button
            type="button"
            size="lg"
            variant="outline"
            aria-label="Cancel application"
            disabled={isBusy}
            onClick={onCancel}
          >
            Cancel
          </Button>
        </div>
      );
    case "member":
      return (
        <DropdownMenu>
          <DropdownMenuTrigger
            render={<Button type="button" size="lg" variant="secondary" disabled={isBusy} />}
          >
            {roleTitle}
            <ChevronDown aria-hidden="true" />
            <span className="sr-only">Membership options</span>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-44">
            <DropdownMenuItem variant="destructive" onClick={onLeave}>
              <LogOut aria-hidden="true" />
              Leave clan
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      );
    default:
      return (
        <Button type="button" size="lg" variant="secondary" disabled>
          {CLOSED[state]}
        </Button>
      );
  }
}
