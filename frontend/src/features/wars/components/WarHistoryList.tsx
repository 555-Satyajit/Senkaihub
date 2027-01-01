import { Badge } from "@/components/ui/badge";
import { ClanCrest } from "@/features/clans";
import type { ClanWarItem, ClanWarPage } from "../model/war";
import { localTime } from "../model/war-clock";
import { OUTCOME_LABELS } from "../model/war-view";

type WarRecordCounts = ClanWarPage["record"];

export const recordText = ({ wins, draws, losses, byes }: WarRecordCounts) =>
  `${wins} won, ${draws} drawn, ${losses} lost${byes ? `, ${byes} without an opponent` : ""}`;

/** The clan's record, in its last season and over all of them. */
export function WarRecord({ record, season }: Pick<ClanWarPage, "record" | "season">) {
  return (
    <dl className="grid gap-3 text-sm sm:grid-cols-2">
      {season && (
        <div>
          <dt className="text-xs text-muted-foreground">Season {season.number}</dt>
          <dd className="text-foreground">
            <strong>
              Rank {season.rank} · {season.vp} VP
            </strong>
            <br />
            {recordText(season)}
          </dd>
        </div>
      )}
      <div>
        <dt className="text-xs text-muted-foreground">All seasons</dt>
        <dd className="text-foreground">{recordText(record)}</dd>
      </div>
    </dl>
  );
}

export function WarHistoryList({ wars }: { wars: ClanWarItem[] }) {
  return (
    <ol className="divide-y divide-border/40">
      {wars.map((war) => (
        <li key={war.war_id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
          <ClanCrest
            clan={war.opponent ?? { tag: "–", crest_url: "" }}
            size={40}
            className="size-10 text-xs"
          />
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold break-words text-foreground">
              {war.outcome === "bye"
                ? "No opponent"
                : `Against ${war.opponent?.name ?? "a clan that is gone"}`}
            </p>
            <p className="text-xs break-words text-muted-foreground">
              Season {war.season}, war {war.number} · {war.theme} ·{" "}
              <time dateTime={war.results_at}>{localTime(war.results_at)}</time>
            </p>
          </div>
          <p className="flex items-center gap-2 text-sm text-foreground tabular-nums">
            {war.outcome !== "bye" && (
              <span>
                <span className="sr-only">Duels: </span>
                {war.duels_won}–{war.duels_lost}
              </span>
            )}
            <Badge variant={war.outcome === "win" ? "default" : "secondary"}>
              {OUTCOME_LABELS[war.outcome]}
            </Badge>
            <span className="text-xs text-muted-foreground">+{war.vp} VP</span>
          </p>
        </li>
      ))}
    </ol>
  );
}
