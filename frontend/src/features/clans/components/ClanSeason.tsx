import { Medal, Swords } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ClanCardData, ClanDetails } from "../model/clan";
import { awardLabel, seasonLabel } from "../model/clan-labels";

/** The clan's place in the running season of clan wars. Nothing while it has none. */
export function ClanSeasonPlace({ clan }: { clan: Pick<ClanCardData, "season_rank" | "season_vp"> }) {
  const label = seasonLabel(clan);
  if (!label) return null;
  return (
    <span className="flex items-center gap-1.5">
      <Swords role="img" aria-label="Clan wars" className="size-4 text-accent" />
      {label}
    </span>
  );
}

/** What it won in finished seasons. */
export function ClanAwards({ awards }: { awards: ClanDetails["awards"] }) {
  if (awards.length === 0) return null;
  return (
    <ul aria-label="Awards" className="flex flex-wrap gap-2">
      {awards.map((award) => (
        <li key={award.season}>
          <Badge variant="outline" className="border-accent/50 text-accent">
            <Medal aria-hidden="true" />
            {awardLabel(award)}
          </Badge>
        </li>
      ))}
    </ul>
  );
}
