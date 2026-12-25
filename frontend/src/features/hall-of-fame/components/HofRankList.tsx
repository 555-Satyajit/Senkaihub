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

/** The ranks below the podium, one row each. */
export function HofRankList({
  entries,
  onSharded,
}: {
  entries: HallOfFameEntry[];
  onSharded: OnHofSharded;
}) {
  return (
    <ol role="list" aria-label="More winners" className="flex flex-col gap-2">
      {entries.map((entry) => {
        const card = hofCard(entry);
        return (
          <li key={entry.rank}>
            <Card className="relative flex-row items-center gap-3 p-2.5">
              <HofRankBadge rank={entry.rank} className="min-w-12" />
              <HofImage card={card} compact className="size-16 shrink-0" />
              {/* On narrow screens the action wraps below, so titles keep their room. */}
              <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1.5">
                <div className="flex min-w-0 flex-1 basis-40 flex-col gap-0.5">
                  <HofTitle card={card} />
                  <HofAuthor card={card} />
                  <HofStats entry={entry} />
                </div>
                <HofAction entry={entry} onSharded={onSharded} />
              </div>
            </Card>
          </li>
        );
      })}
    </ol>
  );
}
