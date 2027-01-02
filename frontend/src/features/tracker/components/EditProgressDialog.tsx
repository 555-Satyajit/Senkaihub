"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { highestUnit, parseUnit, progressQuestion, unitName, type Series } from "../model/series";
import { UnitField } from "./UnitField";

interface EditProgressDialogProps {
  series: Series | null;
  initialUnit: number;
  isSaving: boolean;
  errorMessage: string | null;
  onClose: () => void;
  onSave: (series: Series, unit: number) => void;
}

/** Dialog form to log or edit episode/chapter progress for a single series. */
function EditProgressForm({
  series,
  initialUnit,
  isSaving,
  errorMessage,
  onClose,
  onSave,
}: Omit<EditProgressDialogProps, "series"> & { series: Series }) {
  const max = highestUnit(series);
  const [text, setText] = useState(String(initialUnit));
  const [validationError, setValidationError] = useState<string | null>(null);
  const unitWord = unitName(series.kind);

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault();
    const parsed = parseUnit(text, 0, max);
    if (parsed === null) {
      setValidationError(`Enter a whole number from 0 to ${max}.`);
      return;
    }
    setValidationError(null);
    onSave(series, parsed);
  };

  const shownError = validationError ?? errorMessage;

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-5">
      <DialogHeader>
        <DialogTitle className="font-heading text-lg font-bold">{series.title}</DialogTitle>
        <DialogDescription>
          {series.kind === "manga" ? "Manga" : "Anime"}
          {series.total_confirmed && series.total_units
            ? ` · ${series.total_units} ${unitWord}${series.total_units === 1 ? "" : "s"} total`
            : ""}
        </DialogDescription>
      </DialogHeader>

      <div className="flex flex-col gap-2">
        <Label htmlFor="chronicles-unit-input">{progressQuestion(series.kind)}</Label>
        <UnitField
          id="chronicles-unit-input"
          unit={unitWord}
          value={text}
          onValueChange={(next) => {
            setText(next);
            if (validationError) setValidationError(null);
          }}
          min={0}
          max={max}
          required
          disabled={isSaving}
          isInvalid={Boolean(shownError)}
          describedBy={shownError ? "chronicles-unit-error" : undefined}
        />
        {shownError && (
          <p id="chronicles-unit-error" role="alert" className="text-xs text-destructive">
            {shownError}
          </p>
        )}
      </div>

      <DialogFooter>
        <Button type="button" variant="outline" disabled={isSaving} onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" disabled={isSaving}>
          {isSaving ? "Saving…" : "Save progress"}
        </Button>
      </DialogFooter>
    </form>
  );
}

export function EditProgressDialog({ series, ...rest }: EditProgressDialogProps) {
  return (
    <Dialog open={series !== null} onOpenChange={(open) => !open && rest.onClose()}>
      <DialogContent className="sm:max-w-md">
        {series && <EditProgressForm key={`${series.id}-${rest.initialUnit}`} series={series} {...rest} />}
      </DialogContent>
    </Dialog>
  );
}
