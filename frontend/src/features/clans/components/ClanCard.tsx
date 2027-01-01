import Image from "next/image";
import Link from "next/link";
import { Users } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ClanCardData } from "../model/clan";
import { FOCUS_LABELS, JOIN_POLICY_LABELS, memberCountLabel } from "../model/clan-labels";
import { ClanCrest } from "./ClanCrest";
import { ClanSeasonPlace } from "./ClanSeason";

interface ClanCardProps {
  clan: ClanCardData;
  /** The viewer's own clan slug, when they belong to one. */
  myClanSlug?: string | null;
}

function ctaLabelForClan(clan: ClanCardData, myClanSlug?: string | null): string {
  if (myClanSlug && myClanSlug === clan.slug) return "Enter citadel";
  if (clan.join_policy === "open") return "Join clan";
  if (clan.join_policy === "approval") return "Apply to join";
  return "Invite only";
}

/** One clan in the directory. The whole card opens the clan, through its single link. */
export function ClanCard({ clan, myClanSlug }: ClanCardProps) {
  const ctaLabel = ctaLabelForClan(clan, myClanSlug);

  return (
    <article className="group relative flex h-full flex-col overflow-hidden rounded-[14px] border border-border/50 bg-card transition-colors focus-within:ring-3 focus-within:ring-ring/50 hover:border-primary/40">
      <div className="relative h-28 bg-linear-to-br from-primary/30 via-secondary to-accent/20">
        {clan.banner_url && (
          <Image
            src={clan.banner_url}
            alt=""
            fill
            sizes="(min-width: 1280px) 360px, (min-width: 640px) 50vw, 100vw"
            className="object-cover"
          />
        )}
        <Badge
          variant="secondary"
          className="absolute top-2.5 right-2.5 bg-background/80 text-foreground backdrop-blur-xs"
        >
          {JOIN_POLICY_LABELS[clan.join_policy]}
        </Badge>
      </div>

      <div className="flex flex-1 flex-col gap-2 px-4 pb-4">
        <div className="-mt-6 flex items-center justify-between gap-3">
          <ClanCrest
            clan={clan}
            size={48}
            className="size-12 border-4 border-card bg-secondary text-xs"
          />
          {ctaLabel && (
            <span
              aria-hidden="true"
              style={{ background: "var(--gradient-btn)" }}
              className="pointer-events-none relative z-10 inline-flex h-8 shrink-0 items-center justify-center rounded-[8px] px-3 text-xs font-semibold text-primary-foreground shadow-sm"
            >
              {ctaLabel}
            </span>
          )}
        </div>

        <div className="min-w-0">
          <h3 className="flex min-w-0 items-baseline gap-1.5 font-heading text-base font-bold text-foreground">
            <Link
              href={`/clan/${clan.slug}`}
              className="truncate outline-none group-hover:text-primary after:absolute after:inset-0"
            >
              {clan.name}
            </Link>
            <span className="shrink-0 text-xs font-semibold text-muted-foreground">[{clan.tag}]</span>
          </h3>
          {clan.motto && (
            <p className="mt-1 line-clamp-2 text-sm leading-relaxed break-words text-muted-foreground">
              {clan.motto}
            </p>
          )}
        </div>

        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-2 text-xs text-muted-foreground">
          <div className="flex items-center gap-2">
            <Badge variant="secondary">{FOCUS_LABELS[clan.focus]}</Badge>
            <ClanSeasonPlace clan={clan} />
          </div>
          <span className="flex items-center gap-1.5">
            <Users aria-hidden="true" className="size-3.5" />
            {memberCountLabel(clan)}
          </span>
        </div>
      </div>
    </article>
  );
}
