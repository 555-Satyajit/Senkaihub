"use client";

import Link from "next/link";
import { CalendarDays, Shield, ShieldCheck, Users } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Separator } from "@/components/ui/separator";
import type { ClanDetails } from "../model/clan";
import {
  clanDate,
  displayName,
  FOCUS_LABELS,
  JOIN_POLICY_LABELS,
  memberCountLabel,
  roleTitle,
} from "../model/clan-labels";
import { ClanAwards, ClanSeasonPlace } from "./ClanSeason";

interface ClanInfoDialogProps {
  clan: ClanDetails;
  label?: string;
}

/** Inline trigger that opens full clan details in a modal dialog. */
export function ClanInfoDialog({ clan, label = "see more" }: ClanInfoDialogProps) {
  return (
    <Dialog>
      <DialogTrigger
        render={
          <Button
            type="button"
            variant="link"
            size="xs"
            className="h-auto p-0 text-[13px] font-medium text-foreground/80 underline-offset-4 hover:text-foreground"
          />
        }
      >
        {label}
      </DialogTrigger>
      <DialogContent className="max-h-[85dvh] overflow-y-auto overscroll-contain border border-border/60 bg-card sm:max-w-md">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <span>{clan.name}</span>
            <Badge variant="secondary" className="text-[11px]">
              {clan.tag}
            </Badge>
          </DialogTitle>
          {clan.motto && <DialogDescription>{clan.motto}</DialogDescription>}
        </DialogHeader>

        <div className="flex flex-col gap-3 text-sm">
          {clan.description ? (
            <p className="break-words whitespace-pre-line text-muted-foreground">
              {clan.description}
            </p>
          ) : (
            <p className="text-muted-foreground">No clan description yet.</p>
          )}

          <Separator />

          <dl className="flex flex-col gap-2.5 text-muted-foreground">
            {clan.leader && (
              <div className="flex items-center justify-between gap-2">
                <dt className="flex shrink-0 items-center gap-1.5">
                  <ShieldCheck aria-hidden="true" className="size-4 text-accent" />
                  {roleTitle("leader", clan.role_titles)}
                </dt>
                <dd className="min-w-0 truncate">
                  <Link
                    href={`/profile/${clan.leader.username}`}
                    className="font-medium text-foreground hover:underline"
                  >
                    {displayName(clan.leader)}
                  </Link>
                </dd>
              </div>
            )}

            <div className="flex items-center justify-between gap-2">
              <dt className="flex shrink-0 items-center gap-1.5">
                <Users aria-hidden="true" className="size-4" />
                Members
              </dt>
              <dd className="font-medium text-foreground tabular-nums">
                {memberCountLabel(clan)}
              </dd>
            </div>

            <div className="flex items-center justify-between gap-2">
              <dt className="flex shrink-0 items-center gap-1.5">
                <Shield aria-hidden="true" className="size-4" />
                Joining
              </dt>
              <dd className="font-medium text-foreground">
                {JOIN_POLICY_LABELS[clan.join_policy]}
              </dd>
            </div>

            <div className="flex items-center justify-between gap-2">
              <dt className="flex shrink-0 items-center gap-1.5">
                <CalendarDays aria-hidden="true" className="size-4" />
                Founded
              </dt>
              <dd className="font-medium text-foreground">{clanDate(clan.created_at)}</dd>
            </div>
          </dl>

          <div className="flex flex-wrap items-center gap-2 pt-0.5">
            <Badge variant="secondary">{FOCUS_LABELS[clan.focus]}</Badge>
            <ClanSeasonPlace clan={clan} />
          </div>

          <ClanAwards awards={clan.awards} />
        </div>
      </DialogContent>
    </Dialog>
  );
}
