import type { ReactNode } from "react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { ClanCrest } from "@/features/clans";
import type { War, WarClan } from "../model/war";
import { PHASE_LABELS, type WarFrontView } from "../model/war-view";

function Opponent({ clan }: { clan: WarClan }) {
  return (
    <div className="flex min-w-0 items-center gap-3">
      <span className="font-heading text-sm font-black text-muted-foreground">VS</span>
      <ClanCrest clan={clan} size={48} className="size-12 text-xs" />
      <Link
        href={`/clan/${clan.slug}`}
        className="min-w-0 font-heading font-bold break-words text-foreground hover:underline"
      >
        {clan.name} <span className="text-sm text-muted-foreground">[{clan.tag}]</span>
      </Link>
    </div>
  );
}

interface WarStatusCardProps {
  war: War | null;
  view: WarFrontView;
  countdown: ReactNode;
  /** The buttons this viewer has. */
  actions?: ReactNode;
}

/** The war's theme and phase, and what it means for this clan. */
export function WarStatusCard({ war, view, countdown, actions }: WarStatusCardProps) {
  return (
    <Card className="min-w-0 gap-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center gap-2">
        <Badge role="status">{PHASE_LABELS[view.phase]}</Badge>
        {war && (
          <span className="text-xs font-semibold text-muted-foreground">
            Season {war.season}, war {war.number}
          </span>
        )}
      </div>
      {war && view.phase !== "none" ? (
        <div className="flex min-w-0 flex-col gap-1">
          <p className="text-xs font-semibold text-muted-foreground">Theme</p>
          <h2 className="font-heading text-xl font-black break-words text-foreground sm:text-2xl">
            {war.theme.title}
          </h2>
          {war.theme.description && (
            <p className="max-w-prose text-sm break-words text-muted-foreground">
              {war.theme.description}
            </p>
          )}
        </div>
      ) : (
        <h2 className="font-heading text-xl font-black text-foreground">Clan war</h2>
      )}
      {view.opponent && <Opponent clan={view.opponent} />}
      <p className="max-w-prose text-sm text-foreground">{view.text}</p>
      {countdown}
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </Card>
  );
}
