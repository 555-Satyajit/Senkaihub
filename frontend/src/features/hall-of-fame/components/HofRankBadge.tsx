import { Badge } from "@/components/ui/badge";

const MEDALS: Record<number, string> = {
  1: "bg-apex-gold text-apex-gold-foreground",
  2: "bg-apex-silver text-apex-silver-foreground",
  3: "bg-apex-bronze text-apex-bronze-foreground",
};

/** A rank: a medal for the top 3, plain below. */
export function HofRankBadge({ rank, className = "" }: { rank: number; className?: string }) {
  return (
    <Badge
      className={`h-7 min-w-9 gap-0 px-2 text-sm font-black tabular-nums ${
        MEDALS[rank] ?? "bg-secondary text-secondary-foreground"
      } ${className}`}
    >
      <span className="sr-only">Rank </span>
      <span aria-hidden="true">#</span>
      {rank}
    </Badge>
  );
}
