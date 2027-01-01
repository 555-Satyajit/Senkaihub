"use client";

import { useId } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FieldError } from "@/features/auth";
import {
  REPORT_REASONS,
  needsSourceUrl,
  reportSchema,
  type ReportFailure,
  type ReportFormValues,
  type ReportValues,
} from "../model/report-post";
import { ReportFormActions, ReportNoteField, ReportReasonField } from "./ReportFields";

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

      <Controller
        control={control}
        name="reason"
        render={({ field }) => (
          <ReportReasonField
            reasons={REPORT_REASONS}
            value={field.value}
            firstRef={field.ref}
            error={errors.reason?.message}
            onChange={(value) => {
              field.onChange(value);
              clearErrors(["reason", "sourceUrl"]);
            }}
          />
        )}
      />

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

      <ReportNoteField
        length={note.length}
        error={errors.note?.message}
        inputProps={register("note")}
      />

      <ReportFormActions isSubmitting={isSubmitting} />
    </form>
  );
}
