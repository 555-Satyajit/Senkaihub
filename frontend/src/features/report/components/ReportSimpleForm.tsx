"use client";

import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { FieldError } from "@/features/auth";
import {
  simpleReportSchema,
  type SimpleReportFormValues,
  type SimpleReportValues,
} from "../model/report-simple";
import { ReportFormActions, ReportNoteField, ReportReasonField } from "./ReportFields";

interface ReportSimpleFormProps<Reason extends string> {
  reasons: [Reason, string][];
  /** Resolves to null once the report is sent, or to the message to show. */
  onSubmit: (values: SimpleReportValues<Reason>) => Promise<string | null>;
}

export function ReportSimpleForm<Reason extends string>({
  reasons,
  onSubmit,
}: ReportSimpleFormProps<Reason>) {
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<SimpleReportFormValues>({
    resolver: zodResolver(simpleReportSchema),
    mode: "onTouched",
    defaultValues: { reason: "", note: "" },
  });
  const note = useWatch({ control, name: "note" });

  const submit = handleSubmit(async (values) => {
    const reason = reasons.find(([name]) => name === values.reason)?.[0];
    if (!reason) return;
    const message = await onSubmit({ reason, note: values.note });
    if (message) setError("root.server", { message });
  });

  return (
    <form onSubmit={submit} noValidate className="flex min-w-0 flex-col gap-4">
      {errors.root?.server?.message && (
        <div role="alert">
          <FieldError id="report-error" message={errors.root.server.message} />
        </div>
      )}
      <Controller
        control={control}
        name="reason"
        render={({ field }) => (
          <ReportReasonField
            reasons={reasons}
            value={reasons.find(([name]) => name === field.value)?.[0]}
            firstRef={field.ref}
            error={errors.reason?.message}
            onChange={field.onChange}
          />
        )}
      />
      <ReportNoteField
        length={note.length}
        error={errors.note?.message}
        inputProps={register("note")}
      />
      <ReportFormActions isSubmitting={isSubmitting} />
    </form>
  );
}
