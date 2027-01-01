import type { ReactNode } from "react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { ClanCrest } from "@/features/clans";
import type { War, WarClan } from "../model/war";
import { PHASE_LABELS, type WarFrontView } from "../model/war-view";

function MatchupSide({ clan, layout = "stack" }: { clan: WarClan; layout?: "stack" | "inline" }) {
  return (
    <Link
      href={`/clan/${clan.slug}`}
      className={
        layout === "stack"
          ? "flex min-w-0 flex-col items-center gap-2 text-center hover:underline"
          : "flex min-w-0 items-center gap-2.5 hover:underline"
      }
    >
      <ClanCrest
        clan={clan}
        size={48}
        className="size-12 rounded-[10px] border border-border/50 text-xs"
      />
      <span className="max-w-full line-clamp-2 font-heading text-sm font-bold leading-tight break-words text-foreground">
        {clan.name}
      </span>
    </Link>
  );
}

interface WarStatusCardProps {
  war: War | null;
  view: WarFrontView;
  /** This clan's mini identity, for the symmetrical head-to-head matchup strip. */
  clan?: WarClan;
  countdown: ReactNode;
  /** The buttons this viewer has. */
  actions?: ReactNode;
}

/** Borderless war detail header: phase, theme, matchup, countdown, and actions. */
export function WarStatusCard({ war, view, clan, countdown, actions }: WarStatusCardProps) {
  return (
    <section className="flex min-w-0 flex-col gap-4 py-1">
      <div className="flex flex-wrap items-center gap-2">
        <Badge
          role="status"
          style={view.phase !== "none" ? { background: "var(--gradient-btn)" } : undefined}
          className="h-5 rounded-[5px] border-0 px-2 text-[10px] font-bold tracking-wide text-primary-foreground uppercase"
        >
          {PHASE_LABELS[view.phase]}
        </Badge>
        {war && (
          <span className="text-xs font-medium text-muted-foreground">
            Season {war.season} · War {war.number}
          </span>
        )}
      </div>

      {war && view.phase !== "none" ? (
        <div className="flex min-w-0 flex-col gap-1">
          <h2 className="font-heading text-2xl font-black tracking-tight break-words text-foreground sm:text-3xl">
            {war.theme.title}
          </h2>
          {war.theme.description && (
            <p className="max-w-prose text-sm leading-relaxed break-words text-muted-foreground">
              {war.theme.description}
            </p>
          )}
        </div>
      ) : (
        <h2 className="font-heading text-xl font-black text-foreground">Clan war</h2>
      )}

      {view.opponent && (
        <div className="border-y border-border/50 py-4">
          {clan ? (
            <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-start gap-3">
              <MatchupSide clan={clan} />
              <span className="flex h-12 shrink-0 items-center font-heading text-xs font-black tracking-wider text-muted-foreground">
                VS
              </span>
              <MatchupSide clan={view.opponent} />
            </div>
          ) : (
            <div className="flex min-w-0 items-center gap-3">
              <span className="shrink-0 font-heading text-xs font-black tracking-wider text-muted-foreground">
                VS
              </span>
              <MatchupSide clan={view.opponent} layout="inline" />
            </div>
          )}
        </div>
      )}

      <p className="max-w-prose text-sm text-foreground/90">{view.text}</p>
      {countdown}
      {actions && <div className="flex flex-wrap gap-2 pt-0.5">{actions}</div>}
    </section>
  );
}
