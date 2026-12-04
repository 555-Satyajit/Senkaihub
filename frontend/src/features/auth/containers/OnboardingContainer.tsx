"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AuthPageShell } from "../components/AuthPageShell";
import { AuthStatusCard } from "../components/AuthStatusCard";
import { BackToSignInButton } from "../components/BackToSignInButton";
import { OnboardingForm } from "../components/OnboardingForm";
import { useCompleteOnboarding } from "../hooks/use-complete-onboarding";
import { useCurrentUser } from "../hooks/use-current-user";
import { useLogout } from "../hooks/use-logout";
import { useUsernameAvailability } from "../hooks/use-username-availability";
import { LOGIN_PATH, ONBOARDING_PATH, safeNextPath } from "../model/auth-redirect";
import { onboardingSubmitError } from "../model/onboarding-errors";
import type { OnboardingFormValues } from "../model/onboarding-schema";
import { suggestUsername } from "../model/username-suggestions";

export function OnboardingContainer() {
  const router = useRouter();
  const next = safeNextPath(useSearchParams().get("next"));
  const { user, isLoading, isError, refetch } = useCurrentUser();
  const onboarding = useCompleteOnboarding();
  const logout = useLogout();
  // Only rendered after the session loads on the client, so a random default can't mismatch SSR.
  const [defaultUsername] = useState(suggestUsername);
  const [username, setUsername] = useState(defaultUsername);
  const availability = useUsernameAvailability(username);

  // "Back to Sign In" handles its own redirect after logging out.
  const isLeaving = logout.isPending || logout.isSuccess;
  const isSignedOut = !isLoading && !isError && !user && !isLeaving;
  const isAlreadyOnboarded = Boolean(user && !user.needs_onboarding && !onboarding.isPending);

  useEffect(() => {
    if (isSignedOut) {
      router.replace(`${LOGIN_PATH}?next=${encodeURIComponent(ONBOARDING_PATH)}`);
    } else if (isAlreadyOnboarded) {
      router.replace(next);
    }
  }, [isSignedOut, isAlreadyOnboarded, next, router]);

  const handleSubmit = async (values: OnboardingFormValues) => {
    try {
      await onboarding.mutateAsync(values);
      return null; // The effect above redirects once the user is marked as onboarded.
    } catch (error) {
      return onboardingSubmitError(error);
    }
  };

  if (isError) {
    return (
      <AuthPageShell>
        <AuthStatusCard message="We couldn't load your account." onRetry={() => refetch()} />
      </AuthPageShell>
    );
  }

  if (!user || isAlreadyOnboarded) {
    return (
      <AuthPageShell>
        <AuthStatusCard message={isAlreadyOnboarded ? "Taking you in…" : "Loading your account…"} />
      </AuthPageShell>
    );
  }

  // Signed-in users would bounce straight back here from /login, so end the session first.
  const backToSignIn = (
    <BackToSignInButton
      isPending={logout.isPending}
      onClick={() => logout.mutate(undefined, { onSuccess: () => router.replace(LOGIN_PATH) })}
    />
  );

  return (
    <AuthPageShell headerAction={backToSignIn}>
      <OnboardingForm
        email={user.email}
        defaultUsername={defaultUsername}
        availability={availability}
        isSaving={onboarding.isPending || onboarding.isSuccess}
        onUsernameChange={setUsername}
        onSubmit={handleSubmit}
      />
    </AuthPageShell>
  );
}
