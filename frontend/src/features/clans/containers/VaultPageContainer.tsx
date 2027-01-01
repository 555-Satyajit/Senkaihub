"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Archive, ArrowLeft, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SeriesTile } from "@/features/tracker";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { ClanSuspendedNotice } from "../components/ClanSuspendedNotice";
import { ClanBottomNav } from "../components/ClanTabs";
import { runClanAction } from "../hooks/use-clan-actions";
import { useArchiveVault, useClanVault } from "../hooks/use-clan-vaults";
import { useClan } from "../hooks/use-clans";
import type { ClanDetails } from "../model/clan";
import type { ClanConfirmation } from "../model/clan-confirmation";
import { clanErrorMessage } from "../model/clan-errors";
import { clanTabHref, clanTabs, clanTools } from "../model/clan-tabs";
import { postInVaultHref } from "../model/vault-view";
import { VaultDiscussionContainer } from "./VaultDiscussionContainer";

interface VaultPageContainerProps {
  slug: string;
  vaultId: number;
  /** From the server; missing when the API didn't answer it. */
  initialClan?: ClanDetails;
}

/** One spoiler vault: how far the viewer is, the posts that are open, and counts of the rest. */
export function VaultPageContainer({ slug, vaultId, initialClan }: VaultPageContainerProps) {
  const router = useRouter();
  const { data: clan } = useClan(slug, initialClan);
  const { vault, isMissing, error, retry } = useClanVault(slug, vaultId);
  const archive = useArchiveVault(slug);
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);
  const vaultsHref = clanTabHref(slug, "vaults");
  const isMember = clan ? clan.viewer.role !== null : true;
  const canManage = clan ? clanTools(clan.viewer.permissions).length > 0 : false;
  const navTabs = clanTabs({ isMember, canManage });
  const bottomNav = (
    <ClanBottomNav
      tab="vaults"
      tabs={navTabs}
      onTabChange={(next) => router.push(clanTabHref(slug, next))}
    />
  );

  if (isMissing) {
    return (
      <>
        <ClanMessage
          title="You can't open this vault"
          text="It was archived, or it belongs to a clan you aren't in."
          action={
            <Button variant="outline" nativeButton={false} render={<Link href={`/clan/${slug}`} />}>
              Go to the clan
            </Button>
          }
        />
        {bottomNav}
      </>
    );
  }
  if (error) {
    return (
      <>
        <ClanMessage
          title="We couldn't load this vault"
          text={clanErrorMessage(error)}
          onRetry={retry}
        />
        {bottomNav}
      </>
    );
  }
  if (!vault) {
    return (
      <>
        <ClanListSkeleton label="Loading the vault" />
        {bottomNav}
      </>
    );
  }

  const isSuspended = Boolean(clan?.is_suspended);
  const canArchive = !isSuspended && clan?.viewer.permissions.includes("manage_vaults");
  const askToArchive = () =>
    setConfirmation({
      title: `Archive the ${vault.series.title} vault?`,
      text: "It closes for good. Its posts aren’t deleted, but only the people who wrote them can still open them, and only with a direct link.",
      confirmLabel: "Archive vault",
      onConfirm: () =>
        runClanAction(async () => {
          await archive.mutateAsync(vaultId);
          router.push(vaultsHref);
        }, "Vault archived."),
    });

  return (
    <div className="mx-auto flex w-full max-w-3xl min-w-0 flex-col gap-5">
      <Button
        variant="ghost"
        size="sm"
        nativeButton={false}
        render={<Link href={vaultsHref} />}
        className="-mb-2 self-start"
      >
        <ArrowLeft aria-hidden="true" />
        All vaults
      </Button>

      <SeriesTile series={vault.series} as="h1" className="min-h-28 rounded-[12px]" />
      {clan?.is_suspended && <ClanSuspendedNotice isLeader={clan.viewer.role === "leader"} />}

      <VaultDiscussionContainer slug={slug} vault={vault}>
        {!isSuspended && (
          <Button
            style={{ background: "var(--gradient-btn)" }}
            nativeButton={false}
            render={<Link href={postInVaultHref(slug, vaultId)} />}
            className="h-9 rounded-[8px] border-0 px-3.5 font-semibold text-primary-foreground"
          >
            <Plus aria-hidden="true" className="size-4" />
            Post in vault
          </Button>
        )}
        {canArchive && (
          <Button
            variant="outline"
            onClick={askToArchive}
            className="h-9 rounded-[8px] px-3.5"
          >
            <Archive aria-hidden="true" className="size-4" />
            Archive
          </Button>
        )}
      </VaultDiscussionContainer>

      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
      {bottomNav}
    </div>
  );
}
