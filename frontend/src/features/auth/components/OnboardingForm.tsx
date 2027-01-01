"use client";

import { useId } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { DEFAULT_AVATAR_URL } from "../model/avatars";
import { NO_DATE } from "../model/date-of-birth";
import type { OnboardingSubmitError } from "../model/onboarding-errors";
import { onboardingSchema, type OnboardingFormValues } from "../model/onboarding-schema";
import { suggestUsername } from "../model/username-suggestions";
import type { AvailabilityState } from "../model/username-availability";
import { AuthFormCard, AuthSubmitButton } from "./AuthFormCard";
import { AvatarPicker } from "./AvatarPicker";
import { DateOfBirthField } from "./DateOfBirthField";
import { TermsField } from "./TermsField";
import { UsernameField } from "./UsernameField";

interface OnboardingFormProps {
  email: string;
  defaultUsername: string;
  availability: AvailabilityState;
  isSaving: boolean;
  onUsernameChange: (username: string) => void;
  /** Resolves to null on success, or to the field that should show the server's error. */
  onSubmit: (values: OnboardingFormValues) => Promise<OnboardingSubmitError | null>;
}

export function OnboardingForm({
  email,
  defaultUsername,
  availability,
  isSaving,
  onUsernameChange,
  onSubmit,
}: OnboardingFormProps) {
  const headingId = useId();
  const {
    register,
    control,
    handleSubmit,
    setValue,
    setError,
    formState: { errors },
  } = useForm<OnboardingFormValues>({
    resolver: zodResolver(onboardingSchema),
    mode: "onTouched",
    defaultValues: {
      username: defaultUsername,
      avatarUrl: DEFAULT_AVATAR_URL,
      dateOfBirth: NO_DATE,
      acceptTerms: false,
    },
  });
  const username = useWatch({ control, name: "username" });

  const suggestAnother = () => {
    const next = suggestUsername();
    setValue("username", next, { shouldValidate: true, shouldTouch: true });
    onUsernameChange(next);
  };

  const submit = handleSubmit(async (values) => {
    const failure = await onSubmit(values);
    if (!failure) return;
    if (failure.field === "root") setError("root.server", { message: failure.message });
    else setError(failure.field, { message: failure.message }, { shouldFocus: true });
  });

  return (
    <AuthFormCard
      headingId={headingId}
      title="Create your profile"
      description={`Setting up your account for ${email}`}
      errorMessage={errors.root?.server?.message}
    >
      <form onSubmit={submit} noValidate aria-labelledby={headingId} className="flex flex-col gap-6">
        <Controller
          control={control}
          name="avatarUrl"
          render={({ field }) => (
            <AvatarPicker value={field.value} onChange={field.onChange} username={username} />
          )}
        />

        <UsernameField
          registration={register("username", {
            onChange: (event) => onUsernameChange(event.target.value),
          })}
          errorMessage={errors.username?.message}
          availability={availability}
          onSuggest={suggestAnother}
        />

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

        <Controller
          control={control}
          name="acceptTerms"
          render={({ field }) => (
            <TermsField
              checked={field.value}
              onCheckedChange={field.onChange}
              onBlur={field.onBlur}
              inputRef={field.ref}
              errorMessage={errors.acceptTerms?.message}
            />
          )}
        />

        <AuthSubmitButton
          label="Finish setup"
          savingLabel="Saving your profile…"
          isSaving={isSaving}
        />
      </form>
    </AuthFormCard>
  );
}
