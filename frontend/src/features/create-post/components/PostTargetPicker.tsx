"use client";

import { useId, type ReactNode } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import type { PostTarget, TargetClan } from "../model/clan-target";

const PUBLIC = "public";

interface PostTargetPickerProps {
  target: PostTarget;
  /** The clan they can post to, or null. */
  clan: TargetClan | null;
  isKnown: boolean;
  /** They have a clan, but it is suspended. */
  isSuspended: boolean;
  /** Their clan couldn't be looked up. */
  isError: boolean;
  onRetry: () => void;
  onPickPublic: () => void;
  onPickClan: () => void;
  isMembersOnly: boolean;
  onMembersOnlyChange: (membersOnly: boolean) => void;
  /** Optional inline control shown beside the destination dropdown on mobile (e.g. Category). */
  besideTarget?: ReactNode;
  disabled: boolean;
}

const clanLabel = (clan: TargetClan) => `[${clan.tag}] ${clan.name}`;

/** "Post to": the public feed or your clan, and whether only its members see the post. */
export function PostTargetPicker({
  target,
  clan,
  isKnown,
  isSuspended,
  isError,
  onRetry,
  onPickPublic,
  onPickClan,
  isMembersOnly,
  onMembersOnlyChange,
  besideTarget,
  disabled,
}: PostTargetPickerProps) {
  const id = useId();
  // A clan they have left stays listed while it is picked, so the select can show it.
  const listed = "clan" in target ? target.clan : clan;
  const items = [
    { value: PUBLIC, label: "Public feed" },
    ...(listed ? [{ value: listed.slug, label: clanLabel(listed) }] : []),
  ];

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2 lg:flex-col lg:items-stretch lg:gap-1.5">
        <Label id={`${id}-label`} className="hidden font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase lg:block">
          Post to
        </Label>
        <div className="flex flex-wrap items-center gap-2 lg:flex-col lg:items-stretch">
          <Select
            items={items}
            value={"clan" in target ? target.clan.slug : PUBLIC}
            onValueChange={(value) => (value === PUBLIC ? onPickPublic() : onPickClan())}
            disabled={disabled || target.status === "loading"}
          >
            <SelectTrigger
              aria-labelledby={`${id}-label`}
              className="h-9 max-w-56 rounded-[8px] border-border/50 bg-secondary/40 px-3 text-xs font-medium hover:bg-secondary/70 lg:h-10 lg:w-full lg:max-w-none lg:rounded-[10px] lg:text-sm"
            >
              <SelectValue />
            </SelectTrigger>
            <SelectContent align="start">
              {items.map(({ value, label }) => (
                <SelectItem key={value} value={value}>
                  {label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          {besideTarget}
        </div>
        {isSuspended && (
          <p className="text-xs text-muted-foreground">
            Your clan is suspended, so nothing can be posted there.
          </p>
        )}
        {isKnown && !listed && !isSuspended && (
          <Link href="/clans" className="text-xs text-muted-foreground underline hover:text-foreground">
            Find a clan to post with
          </Link>
        )}
      </div>

      {target.status === "loading" && !isError && (
        <p role="status" className="text-xs text-muted-foreground">
          Checking your clan…
        </p>
      )}
      {isError && (
        <div role="alert" className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          We couldn’t check your clan.
          <Button type="button" variant="outline" size="sm" onClick={onRetry}>
            Try again
          </Button>
          {target.status === "loading" && (
            <Button type="button" variant="ghost" size="sm" onClick={onPickPublic}>
              Post to the public feed
            </Button>
          )}
        </div>
      )}
      {target.status === "left" && (
        <p role="alert" className="text-xs text-destructive">
          You’re no longer in {target.clan.name}. Pick where to post.
        </p>
      )}

      {target.status === "clan" && (
        <div className="flex items-start justify-between gap-4 rounded-lg border border-border/50 bg-secondary/25 px-4 py-3">
          <div className="flex min-w-0 flex-col gap-1">
            <Label htmlFor={`${id}-members`} className="cursor-pointer leading-normal">
              Only clan members can see this
            </Label>
            <p id={`${id}-help`} className="text-xs leading-relaxed text-muted-foreground">
              Anyone with a direct image link can still open the image.
            </p>
          </div>
          <Switch
            id={`${id}-members`}
            checked={isMembersOnly}
            onCheckedChange={onMembersOnlyChange}
            disabled={disabled}
            aria-describedby={`${id}-help`}
            className="mt-0.5 shrink-0 cursor-pointer"
          />
        </div>
      )}
    </div>
  );
}
