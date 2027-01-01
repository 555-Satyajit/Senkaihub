import Link from "next/link";
import { ClanCrest } from "@/features/clans";
import type { WarClan } from "../model/war";
import { matchOutcomeText, type DuelView, type MatchView } from "../model/war-view";
import { DuelEntry } from "./DuelEntry";

function MatchClan({ clan, isWinner }: { clan: WarClan | null; isWinner: boolean }) {
  return (
    <div className="flex min-w-0 flex-1 flex-col items-center gap-1.5 text-center">
      <ClanCrest
        clan={clan ?? { tag: "?", crest_url: "" }}
        size={52}
        className={`size-13 rounded-[12px] text-xs ${isWinner ? "ring-2 ring-accent" : ""}`}
      />
      {clan ? (
        <Link
          href={`/clan/${clan.slug}`}
          className="max-w-full truncate font-heading text-sm font-bold text-foreground hover:underline"
        >
          {clan.name}
        </Link>
      ) : (
        <span className="text-sm text-muted-foreground">Clan is gone</span>
      )}
    </div>
  );
}

function duelText(duel: DuelView): string {
  if (!duel.left && !duel.right) return "Neither clan had a drawing";
  if (!duel.winner) return duel.isWalkover ? "Neither drawing counted" : "Draw";
  return duel.isWalkover ? "Won without opponent" : "Decided by votes";
}

/** A finished match: borderless scoreboard and side-by-side duel list. */
export function MatchResult({ match }: { match: MatchView }) {
  return (
    <div className="flex min-w-0 flex-col gap-5">
      <div className="flex flex-col gap-2.5 border-b border-border/50 pb-4">
        <div className="flex items-center justify-center gap-3">
          <MatchClan clan={match.left} isWinner={match.winner === "left"} />
          {!match.isBye && (
            <>
              <div className="shrink-0 px-3 py-1 text-center font-heading text-3xl font-black tracking-tight text-foreground tabular-nums">
                <span className="sr-only">Duels won: </span>
                {match.score[0]}–{match.score[1]}
              </div>
              <MatchClan clan={match.right} isWinner={match.winner === "right"} />
            </>
          )}
        </div>
        <p className="text-center text-xs font-semibold text-accent">{matchOutcomeText(match)}</p>
      </div>

      {match.duels.length > 0 && (
        <ol className="divide-y divide-border/40 lg:grid lg:grid-cols-3 lg:gap-6 lg:divide-y-0">
          {match.duels.map((duel) => (
            <li key={duel.slot} className="flex min-w-0 flex-col gap-3 py-4 first:pt-0 lg:py-0">
              <div className="flex flex-wrap items-center justify-between gap-x-2 text-xs text-muted-foreground">
                <span className="font-heading font-bold text-foreground">Duel {duel.slot}</span>
                <span>{duelText(duel)}</span>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <DuelEntry entry={duel.left} isWinner={duel.winner === "left"} />
                <DuelEntry entry={duel.right} isWinner={duel.winner === "right"} />
              </div>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
