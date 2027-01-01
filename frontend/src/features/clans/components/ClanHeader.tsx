"use client";

import { useState, type ReactNode } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowLeft, ShieldCheck, Users } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import type { ClanDetails } from "../model/clan";
import { displayName, FOCUS_LABELS, memberCountLabel, roleTitle } from "../model/clan-labels";
import { ClanCrest } from "./ClanCrest";
import { ClanAwards, ClanSeasonPlace } from "./ClanSeason";

interface ClanHeaderProps {
  clan: ClanDetails;
  /** Non-member join/apply/pending/sign-in control. Omitted for members. */
  action?: ReactNode;
  /** Optional menu overlaid on top-right of the banner. */
  menu?: ReactNode;
  /** Optional inline trigger ("see more") beside the summary line. */
  moreTrigger?: ReactNode;
}

/** Full-bleed clickable banner, overlaid nav buttons, rounded crest, and stacked leader/meta copy. */
export function ClanHeader({ clan, action, menu, moreTrigger }: ClanHeaderProps) {
  const [isBannerOpen, setIsBannerOpen] = useState(false);
  const summaryLine = clan.description || clan.motto;
  const viewerRoleLabel = clan.viewer.role ? roleTitle(clan.viewer.role, clan.role_titles) : null;

  return (
    <header className="flex flex-col">
      <div className="relative -mx-3 -mt-4 h-36 overflow-hidden bg-linear-to-br from-primary/30 via-secondary to-accent/20 sm:mx-0 sm:mt-0 sm:h-48 sm:rounded-t-2xl">
        {clan.banner_url && (
          <button
            type="button"
            onClick={() => setIsBannerOpen(true)}
            aria-label={`View ${clan.name} banner`}
            className="absolute inset-0 block cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset"
          >
            <Image src={clan.banner_url} alt="" fill preload sizes="100vw" className="object-cover" />
          </button>
        )}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-linear-to-b from-background/45 via-transparent to-background"
        />
        <Button
          variant="secondary"
          size="icon-sm"
          nativeButton={false}
          render={<Link href="/clans" />}
          aria-label="All clans"
          className="absolute top-3 left-3 z-10 rounded-full bg-background/75 backdrop-blur-xs hover:bg-background/95"
        >
          <ArrowLeft aria-hidden="true" />
        </Button>
        {menu && <div className="absolute top-3 right-3 z-10">{menu}</div>}
      </div>

      <div className="relative -mt-10 flex flex-col gap-3 px-1 sm:px-3">
        <div className="flex items-end justify-between gap-3">
          <ClanCrest
            clan={clan}
            size={84}
            preload
            className="pointer-events-none size-18 rounded-2xl border-[3px] border-background bg-card text-base ring-1 ring-border/40 sm:size-21 sm:text-lg"
          />
          {(action || viewerRoleLabel) && (
            <div className="flex shrink-0 items-center gap-2 pb-1">
              {action}
              {!action && viewerRoleLabel && (
                <span
                  style={{ background: "var(--gradient-btn)" }}
                  className="inline-flex h-8 shrink-0 items-center justify-center rounded-sm px-3.5 text-xs font-semibold whitespace-nowrap text-primary-foreground shadow-sm select-none"
                >
                  {viewerRoleLabel}
                </span>
              )}
            </div>
          )}
        </div>

        <div className="flex min-w-0 flex-col gap-1.5">
          <h1 className="font-heading text-[22px] leading-tight font-bold tracking-tight break-words text-foreground sm:text-[26px]">
            {clan.name}
          </h1>

          {clan.leader && (
            <div className="flex min-w-0 items-center gap-1.5 text-[13px] text-muted-foreground">
              <ShieldCheck aria-hidden="true" className="size-3.5 shrink-0 text-accent" />
              <span className="truncate">
                {roleTitle("leader", clan.role_titles)}:{" "}
                <Link
                  href={`/profile/${clan.leader.username}`}
                  className="font-medium text-foreground/95 hover:text-foreground hover:underline"
                >
                  {displayName(clan.leader)}
                </Link>
              </span>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-[13px] text-muted-foreground">
            <span className="inline-flex items-center gap-1 tabular-nums">
              <Users aria-hidden="true" className="size-3.5 shrink-0" />
              <span>{memberCountLabel(clan)}</span>
            </span>
            <span aria-hidden="true">·</span>
            <span>{FOCUS_LABELS[clan.focus]}</span>
            <ClanSeasonPlace clan={clan} />
          </div>

          <div className="flex min-w-0 flex-wrap items-baseline gap-x-1.5 gap-y-0.5 text-[13px] leading-snug text-muted-foreground">
            <p className="max-w-prose truncate">{summaryLine || "No description yet."}</p>
            {moreTrigger && (
              <>
                <span aria-hidden="true">·</span>
                {moreTrigger}
              </>
            )}
          </div>

          <ClanAwards awards={clan.awards} />
        </div>
      </div>

      {clan.banner_url && (
        <Dialog open={isBannerOpen} onOpenChange={setIsBannerOpen}>
          <DialogContent className="w-[95vw] max-w-4xl border-border/60 bg-background/95 p-2 sm:p-4">
            <DialogTitle className="sr-only">{clan.name} banner</DialogTitle>
            <div className="relative h-[60vh] max-h-[700px] w-full">
              <Image
                src={clan.banner_url}
                alt={`${clan.name} banner`}
                fill
                className="object-contain"
                unoptimized
              />
            </div>
          </DialogContent>
        </Dialog>
      )}
    </header>
  );
}
