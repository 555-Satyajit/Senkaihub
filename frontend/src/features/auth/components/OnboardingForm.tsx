"use client";

import { useId } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowRight, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { DEFAULT_AVATAR_URL } from "../model/avatars";
import type { OnboardingSubmitError } from "../model/onboarding-errors";
import { onboardingSchema, type OnboardingFormValues } from "../model/onboarding-schema";
import { suggestUsername } from "../model/username-suggestions";
import type { AvailabilityState } from "../model/username-availability";
import { AuthBrand } from "./AuthPageShell";
import { AvatarPicker } from "./AvatarPicker";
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
    defaultValues: { username: defaultUsername, avatarUrl: DEFAULT_AVATAR_URL, acceptTerms: false },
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
    <Card className="w-full max-w-lg border border-border/80 p-6 sm:p-8 shadow-2xl">
      <CardContent className="p-0 flex flex-col gap-6">
        <div className="flex flex-col items-center text-center gap-2">
          <AuthBrand size="lg" />
          <h1 id={headingId} className="text-2xl font-bold tracking-tight text-foreground mt-1">
            Create your profile
          </h1>
          <p className="text-sm text-muted-foreground">Setting up your account for {email}</p>
        </div>

        {errors.root?.server && (
          <p
            role="alert"
            className="p-3 text-sm rounded-lg bg-destructive/15 border border-destructive/30 text-foreground"
          >
            {errors.root.server.message}
          </p>
        )}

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

          <Button
            type="submit"
            disabled={isSaving}
            className="w-full h-12 rounded-lg bg-(image:--gradient-btn) text-primary-foreground font-semibold text-sm shadow-md hover:brightness-110"
          >
            {isSaving ? (
              <>
                <Loader2 aria-hidden="true" className="size-4 animate-spin" />
                Saving your profile…
              </>
            ) : (
              <>
                Finish setup <ArrowRight aria-hidden="true" className="size-4" />
              </>
            )}
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
