import Link from "next/link";
import { Lock } from "lucide-react";
import { Button } from "@/components/ui/button";
import { unitName } from "@/features/tracker";
import type { VaultLock } from "../model/locked-post";

/** Shown instead of a post its reader hasn't got to yet. */
export function LockedPost({ lock }: { lock: VaultLock }) {
  return (
    <section className="mx-auto flex max-w-lg flex-col items-center gap-4 rounded-lg border border-dashed border-border/60 bg-card px-6 py-14 text-center">
      <span className="flex size-14 items-center justify-center rounded-full bg-accent/15">
        <Lock aria-hidden="true" className="size-6 text-accent" />
      </span>
      <h1 className="font-heading text-xl font-bold text-foreground">
        Locked until {unitName(lock.series_kind)} {lock.unlock_unit}
      </h1>
      <p className="text-sm break-words text-muted-foreground">
        This post is in your clan’s {lock.series_title} vault. It opens once your progress gets
        there.
      </p>
      <Button
        size="lg"
        nativeButton={false}
        render={<Link href={`/clan/${lock.clan_slug}/vaults/${lock.vault_id}`} />}
      >
        Go to the vault
      </Button>
    </section>
  );
}
