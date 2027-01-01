"use client";

import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { FieldError } from "@/features/auth";
import {
  CLAN_REPORT_REASONS,
  clanReportSchema,
  type ClanReportFormValues,
  type ClanReportValues,
} from "../model/report-clan";
import { ReportFormActions, ReportNoteField, ReportReasonField } from "./ReportFields";

interface ReportClanFormProps {
  /** Resolves to null once the report is sent, or to the message to show. */
  onSubmit: (values: ClanReportValues) => Promise<string | null>;
}

export function ReportClanForm({ onSubmit }: ReportClanFormProps) {
  const {
    register,
    control,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<ClanReportFormValues, unknown, ClanReportValues>({
    resolver: zodResolver(clanReportSchema),
    mode: "onTouched",
    defaultValues: { reason: undefined, note: "" },
  });
  const note = useWatch({ control, name: "note" });

  const submit = handleSubmit(async (values) => {
    const message = await onSubmit(values);
    if (message) setError("root.server", { message });
  });

  return (
    <form onSubmit={submit} noValidate className="flex min-w-0 flex-col gap-4">
      {errors.root?.server?.message && (
        <div role="alert">
          <FieldError id="report-clan-error" message={errors.root.server.message} />
        </div>
      )}
      <Controller
        control={control}
        name="reason"
        render={({ field }) => (
          <ReportReasonField
            reasons={CLAN_REPORT_REASONS}
            value={field.value}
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
