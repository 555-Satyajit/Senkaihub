"use client";

import { useState } from "react";
import { Lock, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { OpenVaultDialog } from "../components/OpenVaultDialog";
import { VaultCard } from "../components/VaultCard";
import { runClanAction } from "../hooks/use-clan-actions";
import { useClanVaults, useCreateVault } from "../hooks/use-clan-vaults";
import type { ClanDetails } from "../model/clan";
import { clanErrorMessage } from "../model/clan-errors";

/** The clan's spoiler vaults, for its members. */
export function ClanVaultsContainer({ clan }: { clan: ClanDetails }) {
  const vaults = useClanVaults(clan.slug);
  const create = useCreateVault(clan.slug);
  const [isOpening, setIsOpening] = useState(false);
  const canOpen = clan.viewer.permissions.includes("manage_vaults") && !clan.is_suspended;

  return (
    <section
      aria-labelledby="clan-vaults-heading"
      className="mx-auto flex w-full max-w-3xl min-w-0 flex-col gap-3 pt-1"
    >
      <div className="flex items-center justify-between gap-3 border-b border-border/50 pb-3">
        <div className="min-w-0">
          <h2
            id="clan-vaults-heading"
            className="font-heading text-xl font-black tracking-tight text-foreground"
          >
            Vaults
          </h2>
          <p className="text-xs text-muted-foreground">
            Spoiler-free series discussions. Posts open as you progress.
          </p>
        </div>
        {canOpen && (
          <Button
            type="button"
            style={{ background: "var(--gradient-btn)" }}
            onClick={() => setIsOpening(true)}
            className="size-9 shrink-0 rounded-full border-0 p-0 text-primary-foreground sm:h-9 sm:w-auto sm:rounded-[8px] sm:px-3.5"
          >
            <Plus aria-hidden="true" className="size-4" />
            <span className="max-sm:sr-only">Open a vault</span>
          </Button>
        )}
      </div>

      {vaults.isPending && <ClanListSkeleton label="Loading vaults" />}
      {vaults.isError && !vaults.data && (
        <ClanMessage
          title="We couldn't load the vaults"
          text={clanErrorMessage(vaults.error)}
          onRetry={() => void vaults.refetch()}
        />
      )}
      {vaults.data?.length === 0 && (
        <div className="flex flex-col items-center gap-2 py-14 text-center">
          <Lock aria-hidden="true" className="size-6 text-muted-foreground/70" />
          <p className="font-heading text-base font-bold text-foreground">No vaults yet</p>
          <p className="max-w-xs text-sm text-muted-foreground">
            {canOpen
              ? "Open the first one for a series your clan is watching or reading."
              : "Your clan’s leaders can open one for a series."}
          </p>
        </div>
      )}
      {vaults.data && vaults.data.length > 0 && (
        <ul className="divide-y divide-border/40">
          {vaults.data.map((vault) => (
            <li key={vault.id}>
              <VaultCard slug={clan.slug} vault={vault} />
            </li>
          ))}
        </ul>
      )}

      <OpenVaultDialog
        open={isOpening}
        onOpenChange={setIsOpening}
        onOpenVault={(series) =>
          runClanAction(() => create.mutateAsync(series.id), `Opened the ${series.title} vault.`)
        }
      />
    </section>
  );
}
