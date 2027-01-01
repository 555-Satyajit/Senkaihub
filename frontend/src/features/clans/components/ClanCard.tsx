import Image from "next/image";
import Link from "next/link";
import { Users } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ClanCardData } from "../model/clan";
import { FOCUS_LABELS, JOIN_POLICY_LABELS, memberCountLabel } from "../model/clan-labels";
import { ClanCrest } from "./ClanCrest";
import { ClanSeasonPlace } from "./ClanSeason";

/** One clan in the directory. The whole card opens the clan, through its single link. */
export function ClanCard({ clan }: { clan: ClanCardData }) {
  return (
    <article className="group relative flex h-full flex-col overflow-hidden rounded-lg border border-border/50 bg-card transition-colors focus-within:ring-3 focus-within:ring-ring/50 hover:border-primary/40">
      <div className="relative h-28 bg-linear-to-br from-primary/30 via-secondary to-accent/20">
        {clan.banner_url && (
          <Image
            src={clan.banner_url}
            alt=""
            fill
            sizes="(min-width: 1280px) 400px, (min-width: 640px) 50vw, 100vw"
            className="object-cover"
          />
        )}
      </div>

      <div className="flex flex-1 flex-col gap-3 px-4 pb-4">
        <div className="-mt-7 flex items-end gap-3">
          <ClanCrest clan={clan} size={56} className="size-14 border-4 border-card bg-secondary text-xs" />
          <Badge variant="outline" className="mb-1">
            {JOIN_POLICY_LABELS[clan.join_policy]}
          </Badge>
        </div>

        <div className="min-w-0">
          <h3 className="flex min-w-0 items-baseline gap-2 font-heading text-base font-bold text-foreground">
            <Link
              href={`/clan/${clan.slug}`}
              className="truncate outline-none group-hover:text-primary after:absolute after:inset-0"
            >
              {clan.name}
            </Link>
            <span className="shrink-0 text-xs font-semibold text-muted-foreground">[{clan.tag}]</span>
          </h3>
          {clan.motto && (
            <p className="mt-1 line-clamp-2 text-sm break-words text-muted-foreground">{clan.motto}</p>
          )}
        </div>

        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-border/40 pt-3 text-xs text-muted-foreground">
          <span>{FOCUS_LABELS[clan.focus]}</span>
          <ClanSeasonPlace clan={clan} />
          <span className="flex items-center gap-1.5">
            <Users aria-hidden="true" className="size-3.5" />
            {memberCountLabel(clan)}
          </span>
        </div>
      </div>
    </article>
  );
}
