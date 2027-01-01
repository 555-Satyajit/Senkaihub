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
        size={48}
        className={`size-12 text-xs ${isWinner ? "ring-2 ring-accent" : ""}`}
      />
      {clan ? (
        <Link
          href={`/clan/${clan.slug}`}
          className="max-w-full text-sm font-bold break-words text-foreground hover:underline"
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
  if (!duel.winner) return duel.isWalkover ? "Neither drawing counted" : "A draw";
  return duel.isWalkover ? "Won without an opponent" : "Decided by votes";
}

/** A finished match: the score and, side by side, the drawings of each duel. */
export function MatchResult({ match }: { match: MatchView }) {
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <div className="flex items-start justify-center gap-3">
        <MatchClan clan={match.left} isWinner={match.winner === "left"} />
        {!match.isBye && (
          <>
            <p className="pt-2 font-heading text-2xl font-black text-foreground tabular-nums">
              <span className="sr-only">Duels won: </span>
              {match.score[0]}–{match.score[1]}
            </p>
            <MatchClan clan={match.right} isWinner={match.winner === "right"} />
          </>
        )}
      </div>
      <p className="text-center text-sm font-semibold text-accent">{matchOutcomeText(match)}</p>
      {match.duels.length > 0 && (
        <ol className="grid gap-4 lg:grid-cols-3">
          {match.duels.map((duel) => (
            <li
              key={duel.slot}
              className="flex min-w-0 flex-col gap-3 rounded-lg border border-border/50 p-3"
            >
              <p className="flex flex-wrap justify-between gap-x-3 text-xs text-muted-foreground">
                <span className="font-semibold text-foreground">Duel {duel.slot}</span>
                {duelText(duel)}
              </p>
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
