"use client";

import { useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { ImportListContainer } from "@/features/tracker";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { LockedPostGroups } from "../components/LockedPostGroups";
import { VaultProgressForm } from "../components/VaultProgressForm";
import { runClanAction } from "../hooks/use-clan-actions";
import { useRefreshAfterImport, useVaultProgress } from "../hooks/use-clan-vaults";
import { useVaultPosts } from "../hooks/use-vault-posts";
import type { ClanVault } from "../model/clan";
import type { ClanConfirmation } from "../model/clan-confirmation";
import {
  needsUnlockConfirmation,
  progressSavedText,
  unlockQuestion,
  type Reveal,
} from "../model/vault-view";
import { VaultPostList } from "../components/VaultPostList";

interface VaultDiscussionContainerProps {
  slug: string;
  vault: ClanVault;
  /** The buttons between the progress and the posts. */
  children: ReactNode;
}

/** The progress of a vault's viewer and what it opens. */
export function VaultDiscussionContainer({ slug, vault, children }: VaultDiscussionContainerProps) {
  const { series, my_unit: unit } = vault;
  const router = useRouter();
  const list = useVaultPosts(slug, vault.id);
  const progress = useVaultProgress(unit);
  const refreshAfterImport = useRefreshAfterImport();
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);
  const [reveal, setReveal] = useState<Reveal | null>(null);

  // Set before the new posts arrive, so they are known as new when they first show up.
  const revealFromHere = () =>
    setReveal({ fromUnit: unit, shownIds: new Set(list.posts.map(({ id }) => id)) });

  const save = async (next: number) => {
    const { locked } = list;
    if (next > unit) revealFromHere();
    else setReveal(null);
    // The toast is also what a screen reader reads out.
    await runClanAction(
      () => progress.mutateAsync({ seriesId: series.id, unit: next }),
      progressSavedText(series.kind, locked, unit, next),
    );
    router.refresh(); // post pages opened before are kept by the router, locked or not
  };

  const askOrSave = (next: number) => {
    if (!needsUnlockConfirmation(list.locked, unit, next)) return void save(next);
    setConfirmation({
      title: "Unlock these posts?",
      text: unlockQuestion(series.kind, list.locked, next),
      confirmLabel: "Unlock",
      isHarmless: true,
      onConfirm: async () => {
        void save(next); // the dialog closes first: nothing is read out from behind it
        return true;
      },
    });
  };

  return (
    <>
      <VaultProgressForm
        series={series}
        unit={unit}
        isSaving={progress.isPending}
        onSave={askOrSave}
      />
      <div className="flex flex-wrap gap-2">
        {children}
        <ImportListContainer
          onChanged={async () => {
            revealFromHere();
            await refreshAfterImport();
            router.refresh();
          }}
        />
      </div>
      <LockedPostGroups kind={series.kind} locked={list.locked ?? []} />
      <VaultPostList kind={series.kind} list={list} reveal={reveal} />
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </>
  );
}
