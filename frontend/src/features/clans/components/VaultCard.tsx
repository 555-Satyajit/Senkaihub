import Link from "next/link";
import { ChevronRight, Lock, LockOpen } from "lucide-react";
import { Progress } from "@/components/ui/progress";
import type { ClanVault } from "../model/clan";
import { progressLabel, vaultHref } from "../model/vault-view";

const TILE_TONES = [
  "from-primary/40 via-primary/20 to-card",
  "from-accent/35 via-secondary to-card",
  "from-primary/25 via-secondary to-accent/25",
  "from-secondary via-primary/25 to-card",
];

/** One borderless vault row in the clan's list. */
export function VaultCard({ slug, vault }: { slug: string; vault: ClanVault }) {
  const { series, my_unit: unit } = vault;
  const total = series.total_confirmed ? series.total_units : null;
  const initials = series.title
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word[0] ?? "")
    .join("")
    .toUpperCase();

  return (
    <Link
      href={vaultHref(slug, vault.id)}
      aria-label={`Open the ${series.title} vault`}
      className="group flex w-full items-center gap-3.5 px-1 py-3.5 transition-colors hover:bg-secondary/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <div
        aria-hidden="true"
        className={`flex h-14 w-12 shrink-0 flex-col items-center justify-center rounded-[10px] border border-border/40 bg-linear-to-br text-center ${
          TILE_TONES[series.id % TILE_TONES.length]
        }`}
      >
        <span className="font-heading text-sm font-black tracking-tight text-foreground">
          {initials}
        </span>
      </div>

      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <div className="flex items-baseline justify-between gap-2">
          <h3 className="truncate font-heading text-sm font-bold text-foreground">
            {series.title}
          </h3>
          <span className="shrink-0 text-[10px] font-semibold tracking-wide text-muted-foreground uppercase">
            {series.kind === "manga" ? "Manga" : "Anime"}
          </span>
        </div>

        <p className="truncate text-xs text-muted-foreground tabular-nums">
          {progressLabel(series.kind, unit, total)}
        </p>

        {total && (
          <Progress
            value={unit}
            max={total}
            aria-label={`Your progress in ${series.title}`}
            className="h-1.5"
          />
        )}

        <p className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-muted-foreground tabular-nums">
          <span className="inline-flex items-center gap-1">
            <LockOpen aria-hidden="true" className="size-3" />
            {vault.unlocked_count} unlocked
          </span>
          <span className="inline-flex items-center gap-1">
            <Lock aria-hidden="true" className="size-3" />
            {vault.locked_count} locked
          </span>
        </p>
      </div>

      <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-muted-foreground/70" />
    </Link>
  );
}
