"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  ClanConfirmDialog,
  ClanListSkeleton,
  ClanMessage,
  runClanAction,
  type ClanConfirmation,
} from "@/features/clans";
import { WarCard } from "../components/WarCard";
import { WarEntryCard } from "../components/WarEntryCard";
import { useWarEntries, useWithdrawEntry } from "../hooks/use-wars";
import { savedLineup } from "../model/lineup";
import { WAR_ERROR_OVERRIDES, warErrorMessage } from "../model/war-errors";
import { EnterWarContainer } from "./EnterWarContainer";
import { LineupContainer } from "./LineupContainer";

interface WarEntriesContainerProps {
  canSubmit: boolean;
  canSetLineup: boolean;
  flat?: boolean;
}

/** The viewer's own entry, and every entry of the clan for those who choose the lineup. */
export function WarEntriesContainer({
  canSubmit,
  canSetLineup,
  flat = false,
}: WarEntriesContainerProps) {
  const entries = useWarEntries();
  const withdraw = useWithdrawEntry();
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);

  if (entries.isPending) return <ClanListSkeleton label="Loading entries" />;
  if (!entries.data) {
    return (
      <ClanMessage
        title="We couldn't load the entries"
        text={warErrorMessage(entries.error)}
        onRetry={() => void entries.refetch()}
      />
    );
  }

  const mine = entries.data.find((entry) => entry.is_mine);
  const askToWithdraw = () =>
    setConfirmation({
      title: "Take your drawing back?",
      text: "It leaves the war and only you will see it. You can submit again until entries close.",
      confirmLabel: "Take it back",
      onConfirm: () =>
        runClanAction(
          () => withdraw.mutateAsync(),
          "Your drawing is out of the war",
          WAR_ERROR_OVERRIDES,
        ),
    });

  return (
    <>
      <WarCard title="Your entry" flat={flat}>
        {mine ? (
          <WarEntryCard entry={mine}>
            <Button type="button" variant="outline" onClick={askToWithdraw}>
              Take back
            </Button>
          </WarEntryCard>
        ) : (
          <div className="flex flex-col items-start gap-3">
            <p className="text-sm text-muted-foreground">
              {canSubmit
                ? "You haven't submitted a drawing yet."
                : "You can't submit a drawing to this war."}
            </p>
            {canSubmit && <EnterWarContainer />}
          </div>
        )}
      </WarCard>
      {canSetLineup && (
        <WarCard title="Your clan's entries" flat={flat}>
          {entries.data.length > 0 ? (
            <LineupContainer key={savedLineup(entries.data).join()} entries={entries.data} />
          ) : (
            <p className="text-sm text-muted-foreground">Nobody has submitted a drawing yet.</p>
          )}
        </WarCard>
      )}
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </>
  );
}
