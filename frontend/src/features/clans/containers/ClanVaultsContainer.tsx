"use client";

import { useState } from "react";
import { Plus } from "lucide-react";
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
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="max-w-prose text-sm text-muted-foreground">
          Talk about a series without spoiling it. Each post opens once you reach its episode or
          chapter.
        </p>
        {canOpen && (
          <Button size="lg" onClick={() => setIsOpening(true)}>
            <Plus aria-hidden="true" />
            Open a vault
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
        <ClanMessage
          title="No vaults yet"
          text={
            canOpen
              ? "Open the first one for a series your clan is watching or reading."
              : "Your clan’s leaders can open one for a series."
          }
        />
      )}
      {vaults.data && vaults.data.length > 0 && (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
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
    </div>
  );
}
