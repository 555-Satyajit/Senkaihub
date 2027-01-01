"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import {
  highestUnit,
  parseUnit,
  progressQuestion,
  UnitField,
  unitName,
  type Series,
} from "@/features/tracker";

interface VaultProgressFormProps {
  series: Series;
  /** The saved progress, 0 for none. */
  unit: number;
  isSaving: boolean;
  /** Called with a valid unit that differs from the saved one. */
  onSave: (unit: number) => void;
}

/** "I've watched up to episode [n]". What is typed is only used once it is saved. */
export function VaultProgressForm({ series, unit, isSaving, onSave }: VaultProgressFormProps) {
  const id = useId();
  const [draft, setDraft] = useState({ text: String(unit), savedUnit: unit });
  const [showProblem, setShowProblem] = useState(false);
  // The saved value moved on, here or elsewhere: what was typed before no longer applies.
  if (draft.savedUnit !== unit) {
    setDraft({ text: String(unit), savedUnit: unit });
    setShowProblem(false);
  }

  const max = highestUnit(series);
  const name = unitName(series.kind);
  const next = parseUnit(draft.text, 0, max);
  const isInvalid = showProblem && next === null;

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        if (isSaving) return;
        if (next === null) {
          setShowProblem(true);
          document.getElementById(id)?.focus();
        } else if (next !== unit) onSave(next);
      }}
      className="flex flex-col gap-2 border-b border-border/50 pb-4"
    >
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3">
        <Label htmlFor={id} className="text-sm leading-normal font-bold sm:text-base">
          {progressQuestion(series.kind)}
        </Label>
        <UnitField
          id={id}
          unit={name}
          value={draft.text}
          onValueChange={(text) => {
            setDraft({ text, savedUnit: unit });
            setShowProblem(false);
          }}
          min={0}
          max={max}
          isInvalid={isInvalid}
          describedBy={`${id}-help`}
        />
        {/* Stays focusable while it saves, so the keyboard doesn't lose its place. */}
        <Button
          type="submit"
          variant={next !== null && next !== unit ? "default" : "outline"}
          style={
            next !== null && next !== unit ? { background: "var(--gradient-btn)" } : undefined
          }
          disabled={isSaving}
          focusableWhenDisabled
          className="h-9 rounded-[8px] px-4"
        >
          {isSaving ? "Saving…" : "Save"}
        </Button>
      </div>
      <p
        id={`${id}-help`}
        role={isInvalid ? "alert" : undefined}
        className={`text-xs ${isInvalid ? "text-destructive" : "text-muted-foreground"}`}
      >
        {isInvalid
          ? `Enter a whole number from 0 to ${max}.`
          : `Posts open once you reach the ${name} they are about. Only you see your progress.`}
      </p>
    </form>
  );
}
