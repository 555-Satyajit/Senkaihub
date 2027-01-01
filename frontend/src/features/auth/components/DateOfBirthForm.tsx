"use client";

import { useId } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  dateOfBirthFormSchema,
  NO_DATE,
  type DateOfBirthFormValues,
} from "../model/date-of-birth";
import type { OnboardingSubmitError } from "../model/onboarding-errors";
import { AuthFormCard, AuthSubmitButton } from "./AuthFormCard";
import { DateOfBirthField } from "./DateOfBirthField";

interface DateOfBirthFormProps {
  isSaving: boolean;
  /** Resolves to null on success, or to the server's error. */
  onSubmit: (values: DateOfBirthFormValues) => Promise<OnboardingSubmitError | null>;
}

/** For accounts that finished signing up before we asked for the date. */
export function DateOfBirthForm({ isSaving, onSubmit }: DateOfBirthFormProps) {
  const headingId = useId();
  const {
    control,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<DateOfBirthFormValues>({
    resolver: zodResolver(dateOfBirthFormSchema),
    defaultValues: { dateOfBirth: NO_DATE },
  });

  const submit = handleSubmit(async (values) => {
    const failure = await onSubmit(values);
    if (!failure) return;
    if (failure.field !== "dateOfBirth") setError("root.server", { message: failure.message });
    else setError("dateOfBirth", { message: failure.message }, { shouldFocus: true });
  });

  return (
    <AuthFormCard
      headingId={headingId}
      title="Add your date of birth"
      description="We now ask everyone for it. You only need to do this once."
      errorMessage={errors.root?.server?.message}
    >
      <form onSubmit={submit} noValidate aria-labelledby={headingId} className="flex flex-col gap-6">
        <Controller
          control={control}
          name="dateOfBirth"
          render={({ field }) => (
            <DateOfBirthField
              value={field.value}
              onChange={field.onChange}
              firstRef={field.ref}
              errorMessage={errors.dateOfBirth?.message}
            />
          )}
        />
        <AuthSubmitButton label="Continue" savingLabel="Saving…" isSaving={isSaving} />
      </form>
    </AuthFormCard>
  );
}
