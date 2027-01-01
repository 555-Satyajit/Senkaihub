"use client";

import type { ReactNode } from "react";
import Link from "next/link";
import { LibraryBig } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { clanErrorMessage } from "@/features/clans";
import { highestUnit, UnitField, unitName } from "@/features/tracker";
import type { PostTarget } from "../model/clan-target";

/** The id of the field, so the form can move there when it isn't filled in. */
export const UNLOCK_UNIT_ID = "post-unlock-unit";

interface VaultTargetFieldsProps {
  target: PostTarget;
  error: unknown;
  onRetry: () => void;
  unlockUnit: string;
  onUnlockUnitChange: (value: string) => void;
  showProblem: boolean;
  disabled: boolean;
}

function Notice({ children }: { children: ReactNode }) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-3 rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-foreground"
    >
      {children}
    </div>
  );
}

const writeElsewhere = (
  <Button
    type="button"
    variant="outline"
    size="sm"
    nativeButton={false}
    render={<Link href="/create-post" />}
  >
    Write an ordinary post instead
  </Button>
);

/** The spoiler vault a post goes to and when it is safe, or why that vault can't be used. */
export function VaultTargetFields({
  target,
  error,
  onRetry,
  unlockUnit,
  onUnlockUnitChange,
  showProblem,
  disabled,
}: VaultTargetFieldsProps) {
  if (target.status === "vault-missing") {
    return (
      <Notice>
        <p>You can’t post in this vault. It was archived, or you aren’t in its clan.</p>
        {writeElsewhere}
      </Notice>
    );
  }
  if (target.status === "vault-failed") {
    return (
      <Notice>
        <p>We couldn’t load the vault. {clanErrorMessage(error)}</p>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="outline" size="sm" onClick={onRetry}>
            Try again
          </Button>
          {writeElsewhere}
        </div>
      </Notice>
    );
  }
  if (target.status !== "vault") {
    return (
      <p role="status" className="text-sm text-muted-foreground">
        Loading the vault…
      </p>
    );
  }

  const { series } = target.vault;
  const name = unitName(series.kind);
  const max = highestUnit(series);
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-border/50 bg-secondary/25 px-4 py-3">
      <p className="flex items-center gap-2 text-sm text-foreground">
        <LibraryBig aria-hidden="true" className="size-4 shrink-0 text-accent" />
        <span className="min-w-0 break-words">
          Posting in the <strong>{series.title}</strong> vault
        </span>
      </p>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <Label htmlFor={UNLOCK_UNIT_ID}>Safe after {name}</Label>
        <UnitField
          id={UNLOCK_UNIT_ID}
          unit={name}
          value={unlockUnit}
          onValueChange={onUnlockUnitChange}
          min={1}
          max={max}
          required
          disabled={disabled}
          isInvalid={showProblem}
          describedBy={`${UNLOCK_UNIT_ID}-help`}
        />
      </div>
      <p
        id={`${UNLOCK_UNIT_ID}-help`}
        role={showProblem ? "alert" : undefined}
        className={`text-xs leading-relaxed ${showProblem ? "text-destructive" : "text-muted-foreground"}`}
      >
        {showProblem
          ? `Enter the last ${name} your post talks about, from 1 to ${max}.`
          : `Members who haven’t reached it only see that there is a post. Anyone with a direct image link can still open the image.`}
      </p>
    </div>
  );
}
