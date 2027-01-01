"use client";

import { useId, type Ref } from "react";
import type { UseFormRegisterReturn } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { DialogClose, DialogFooter } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import { FieldError } from "@/features/auth";
import { NOTE_MAX_LENGTH } from "../model/report-note";

interface ReportReasonFieldProps<Reason extends string> {
  reasons: [Reason, string][];
  value: Reason | undefined;
  onChange: (reason: Reason) => void;
  error?: string;
  /** Goes on the first option, so the form can focus it. */
  firstRef: Ref<HTMLButtonElement>;
}

/** Why something is reported. Shared by every report form. */
export function ReportReasonField<Reason extends string>({
  reasons,
  value,
  onChange,
  error,
  firstRef,
}: ReportReasonFieldProps<Reason>) {
  const id = useId();
  return (
    <div className="flex flex-col gap-2">
      <span id={id} className="text-sm font-medium">
        Reason
      </span>
      <RadioGroup
        aria-labelledby={id}
        aria-describedby={error ? `${id}-error` : undefined}
        aria-invalid={Boolean(error)}
        aria-required="true"
        value={value ?? null}
        onValueChange={onChange}
        className="gap-0"
      >
        {reasons.map(([reason, label], index) => (
          <Label key={reason} className="min-h-9 cursor-pointer font-normal">
            <RadioGroupItem value={reason} ref={index === 0 ? firstRef : undefined} />
            {label}
          </Label>
        ))}
      </RadioGroup>
      {error && <FieldError id={`${id}-error`} message={error} />}
    </div>
  );
}

interface ReportNoteFieldProps {
  /** How much has been typed. */
  length: number;
  error?: string;
  inputProps: UseFormRegisterReturn;
}

export function ReportNoteField({ length, error, inputProps }: ReportNoteFieldProps) {
  const id = useId();
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor={id}>Note (optional)</Label>
        <span id={`${id}-count`} className="text-xs text-muted-foreground tabular-nums">
          {length}/{NOTE_MAX_LENGTH}
        </span>
      </div>
      <Textarea
        id={id}
        rows={3}
        maxLength={NOTE_MAX_LENGTH}
        placeholder="Anything that helps us review it"
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : `${id}-count`}
        className="max-h-40"
        {...inputProps}
      />
      {error && <FieldError id={`${id}-error`} message={error} />}
    </div>
  );
}

export function ReportFormActions({ isSubmitting }: { isSubmitting: boolean }) {
  return (
    <DialogFooter>
      <DialogClose disabled={isSubmitting} render={<Button type="button" variant="outline" />}>
        Cancel
      </DialogClose>
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Sending…" : "Send report"}
      </Button>
    </DialogFooter>
  );
}
