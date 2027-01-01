import { Badge } from "@/components/ui/badge";
import { ClanCrest } from "@/features/clans";
import type { ClanWarItem, ClanWarPage } from "../model/war";
import { localTime } from "../model/war-clock";
import { OUTCOME_LABELS } from "../model/war-view";

type WarRecordCounts = ClanWarPage["record"];

export const recordText = ({ wins, draws, losses, byes }: WarRecordCounts) =>
  `${wins} won, ${draws} drawn, ${losses} lost${byes ? `, ${byes} without an opponent` : ""}`;

/** The clan's record as compact stat tiles, plus past wars list. */
export function WarRecord({ record, season }: Pick<ClanWarPage, "record" | "season">) {
  return (
    <dl className={`grid gap-2.5 text-sm ${season ? "grid-cols-2 sm:grid-cols-3" : "grid-cols-1"}`}>
      {season && (
        <>
          <div className="rounded-[12px] border border-border/50 bg-secondary/40 px-3.5 py-2.5">
            <dt className="text-[11px] font-medium text-muted-foreground">
              Season {season.number} rank
            </dt>
            <dd className="mt-0.5 font-heading text-lg font-black text-foreground tabular-nums">
              #{season.rank}
            </dd>
          </div>
          <div className="rounded-[12px] border border-border/50 bg-secondary/40 px-3.5 py-2.5">
            <dt className="text-[11px] font-medium text-muted-foreground">Points</dt>
            <dd className="mt-0.5 font-heading text-lg font-black text-accent tabular-nums">
              {season.vp} VP
            </dd>
          </div>
        </>
      )}
      <div
        className={`rounded-[12px] border border-border/50 bg-secondary/40 px-3.5 py-2.5 ${
          season ? "col-span-2 sm:col-span-1" : ""
        }`}
      >
        <dt className="text-[11px] font-medium text-muted-foreground">All-time record</dt>
        <dd className="mt-0.5 text-xs font-semibold text-foreground sm:text-sm">
          {recordText(record)}
        </dd>
      </div>
    </dl>
  );
}

export function WarHistoryList({ wars }: { wars: ClanWarItem[] }) {
  return (
    <ol className="divide-y divide-border/40 overflow-hidden rounded-[12px] border border-border/50 bg-background/40">
      {wars.map((war) => (
        <li
          key={war.war_id}
          className="flex flex-wrap items-center gap-x-3 gap-y-2 px-3.5 py-3 transition-colors hover:bg-secondary/30"
        >
          <ClanCrest
            clan={war.opponent ?? { tag: "–", crest_url: "" }}
            size={40}
            className="size-10 rounded-[10px] text-xs"
          />
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-foreground">
              {war.outcome === "bye"
                ? "No opponent"
                : `vs ${war.opponent?.name ?? "a clan that is gone"}`}
            </p>
            <p className="truncate text-xs text-muted-foreground">
              S{war.season} · W{war.number} · {war.theme} ·{" "}
              <time dateTime={war.results_at}>{localTime(war.results_at)}</time>
            </p>
          </div>
          <div className="flex shrink-0 items-center gap-2 text-sm tabular-nums">
            {war.outcome !== "bye" && (
              <span className="font-heading font-bold text-foreground">
                <span className="sr-only">Duels: </span>
                {war.duels_won}–{war.duels_lost}
              </span>
            )}
            <Badge
              variant={war.outcome === "win" ? "default" : "secondary"}
              style={war.outcome === "win" ? { background: "var(--gradient-btn)" } : undefined}
              className="h-5 rounded-[6px] border-0 px-2 text-[11px] font-semibold"
            >
              {OUTCOME_LABELS[war.outcome]}
            </Badge>
            <span className="text-xs font-medium text-muted-foreground">+{war.vp} VP</span>
          </div>
        </li>
      ))}
    </ol>
  );
}
