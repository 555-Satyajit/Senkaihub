import { Card } from "@/components/ui/card";
import type { HallOfFameEntry } from "../model/apex-types";
import { hofCard } from "../model/hof-entry";
import {
  HofAction,
  HofAuthor,
  HofStats,
  HofTitle,
  type OnHofSharded,
} from "./HofEntryDetails";
import { HofImage } from "./HofImage";
import { HofRankBadge } from "./HofRankBadge";

/**
 * Second, first, third from left to right on wide screens. Only the picture changes: the list, and
 * so reading and tab order, stays 1, 2, 3. A missing rank leaves no hole, the others move together.
 */
const PLACES: Record<number, string> = {
  1: "sm:order-2 sm:max-w-80 sm:pb-6",
  2: "sm:order-1 sm:max-w-64",
  3: "sm:order-3 sm:max-w-64",
};
const RINGS: Record<number, string> = {
  1: "ring-2 ring-apex-gold",
  2: "ring-apex-silver/50",
  3: "ring-apex-bronze/50",
};

export function HofPodium({
  entries,
  onSharded,
}: {
  entries: HallOfFameEntry[];
  onSharded: OnHofSharded;
}) {
  return (
    <ol
      role="list"
      aria-label="Podium"
      className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-center"
    >
      {entries.map((entry) => {
        const card = hofCard(entry);
        return (
          <li key={entry.rank} className={`min-w-0 sm:flex-1 ${PLACES[entry.rank] ?? ""}`}>
            <Card className={`relative gap-3 p-3 ${RINGS[entry.rank] ?? ""}`}>
              <HofImage
                card={card}
                className={entry.rank === 1 ? "aspect-4/3 sm:aspect-4/5" : "aspect-4/3 sm:aspect-square"}
              />
              <HofRankBadge rank={entry.rank} className="absolute top-5 left-5" />
              <div className="flex min-w-0 flex-col gap-1.5">
                <HofTitle card={card} />
                <HofAuthor card={card} />
                <div className="flex min-h-7 flex-wrap items-center justify-between gap-2">
                  <HofStats entry={entry} />
                  <HofAction entry={entry} onSharded={onSharded} />
                </div>
              </div>
            </Card>
          </li>
        );
      })}
    </ol>
  );
}
