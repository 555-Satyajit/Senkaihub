import Link from "next/link";
import { Lock, LockOpen } from "lucide-react";
import { Progress } from "@/components/ui/progress";
import { SeriesTile } from "@/features/tracker";
import type { ClanVault } from "../model/clan";
import { progressLabel, vaultHref } from "../model/vault-view";

/** One vault in the clan's list. The whole card opens it, through its single link. */
export function VaultCard({ slug, vault }: { slug: string; vault: ClanVault }) {
  const { series, my_unit: unit } = vault;
  const total = series.total_confirmed ? series.total_units : null;
  return (
    <article className="group relative flex h-full flex-col overflow-hidden rounded-lg border border-border/50 bg-card transition-colors focus-within:ring-3 focus-within:ring-ring/50 hover:border-primary/40">
      <SeriesTile series={series} className="h-36" />
      <div className="flex flex-1 flex-col gap-3 p-4">
        <p className="text-sm text-foreground">{progressLabel(series.kind, unit, total)}</p>
        {total && (
          <Progress value={unit} max={total} aria-label={`Your progress in ${series.title}`} />
        )}
        <p className="mt-auto flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
          <span className="flex items-center gap-1.5">
            <LockOpen aria-hidden="true" className="size-3.5" />
            {vault.unlocked_count} unlocked
          </span>
          <span className="flex items-center gap-1.5">
            <Lock aria-hidden="true" className="size-3.5" />
            {vault.locked_count} locked
          </span>
        </p>
      </div>
      <Link
        href={vaultHref(slug, vault.id)}
        aria-label={`Open the ${series.title} vault`}
        className="absolute inset-0 rounded-lg outline-none"
      />
    </article>
  );
}
