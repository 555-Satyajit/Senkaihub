"use client";

import { useId } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button } from "@/components/ui/button";
import { DialogClose, DialogFooter } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import { FieldError } from "@/features/auth";
import {
  NOTE_MAX_LENGTH,
  REPORT_REASONS,
  needsSourceUrl,
  reportSchema,
  type ReportFailure,
  type ReportFormValues,
  type ReportValues,
} from "../model/report-post";

export interface ReportPostFormProps {
  /** Resolves to null once the report is sent, or to the message to show and its field. */
  onSubmit: (values: ReportValues) => Promise<ReportFailure | null>;
}

export function ReportPostForm({ onSubmit }: ReportPostFormProps) {
  const id = useId();
  const {
    register,
    control,
    handleSubmit,
    setError,
    clearErrors,
    formState: { errors, isSubmitting },
  } = useForm<ReportFormValues, unknown, ReportValues>({
    resolver: zodResolver(reportSchema),
    mode: "onTouched",
    defaultValues: { reason: undefined, sourceUrl: "", note: "" },
  });
  const [reason, note] = useWatch({ control, name: ["reason", "note"] });

  const submit = handleSubmit(async (values) => {
    const failure = await onSubmit(values);
    if (!failure) return;
    if (failure.field === "root") setError("root.server", { message: failure.message });
    else setError(failure.field, { message: failure.message }, { shouldFocus: true });
  });

  return (
    <form onSubmit={submit} noValidate className="flex min-w-0 flex-col gap-4">
      {errors.root?.server?.message && (
        <div role="alert">
          <FieldError id={`${id}-root`} message={errors.root.server.message} />
        </div>
      )}

      <div className="flex flex-col gap-2">
        <span id={`${id}-reason`} className="text-sm font-medium">
          Reason
        </span>
        <Controller
          control={control}
          name="reason"
          render={({ field }) => (
            <RadioGroup
              aria-labelledby={`${id}-reason`}
              aria-describedby={errors.reason ? `${id}-reason-error` : undefined}
              aria-invalid={Boolean(errors.reason)}
              aria-required="true"
              value={field.value ?? null}
              onValueChange={(value) => {
                field.onChange(value);
                clearErrors(["reason", "sourceUrl"]);
              }}
              className="gap-0"
            >
              {REPORT_REASONS.map(([value, label], index) => (
                <Label key={value} className="min-h-9 cursor-pointer font-normal">
                  <RadioGroupItem value={value} ref={index === 0 ? field.ref : undefined} />
                  {label}
                </Label>
              ))}
            </RadioGroup>
          )}
        />
        {errors.reason?.message && (
          <FieldError id={`${id}-reason-error`} message={errors.reason.message} />
        )}
      </div>

      {needsSourceUrl(reason) && (
        <div className="flex flex-col gap-2">
          <Label htmlFor={`${id}-source`}>Link to the original (required)</Label>
          <Input
            id={`${id}-source`}
            type="url"
            inputMode="url"
            autoComplete="off"
            autoCapitalize="none"
            spellCheck={false}
            required
            placeholder="https://"
            aria-invalid={Boolean(errors.sourceUrl)}
            aria-describedby={errors.sourceUrl ? `${id}-source-error` : undefined}
            {...register("sourceUrl")}
          />
          {errors.sourceUrl?.message && (
            <FieldError id={`${id}-source-error`} message={errors.sourceUrl.message} />
          )}
        </div>
      )}

      <div className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between gap-2">
          <Label htmlFor={`${id}-note`}>Note (optional)</Label>
          <span id={`${id}-count`} className="text-xs text-muted-foreground tabular-nums">
            {note.length}/{NOTE_MAX_LENGTH}
          </span>
        </div>
        <Textarea
          id={`${id}-note`}
          rows={3}
          maxLength={NOTE_MAX_LENGTH}
          placeholder="Anything that helps us review it"
          aria-invalid={Boolean(errors.note)}
          aria-describedby={errors.note ? `${id}-note-error` : `${id}-count`}
          className="max-h-40"
          {...register("note")}
        />
        {errors.note?.message && <FieldError id={`${id}-note-error`} message={errors.note.message} />}
      </div>

      <DialogFooter>
        <DialogClose disabled={isSubmitting} render={<Button type="button" variant="outline" />}>Cancel</DialogClose>
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Sending…" : "Send report"}
        </Button>
      </DialogFooter>
    </form>
  );
}
