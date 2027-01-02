"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { AccountRefusedCard } from "../components/AccountRefusedCard";
import { AuthPageShell } from "../components/AuthPageShell";
import { AuthStatusCard } from "../components/AuthStatusCard";
import { BackToSignInButton } from "../components/BackToSignInButton";
import { DateOfBirthForm } from "../components/DateOfBirthForm";
import { KeepAccountCard } from "../components/KeepAccountCard";
import { OnboardingForm } from "../components/OnboardingForm";
import { useKeepAccount } from "../hooks/use-account-deletion";
import { useAddDateOfBirth } from "../hooks/use-add-date-of-birth";
import { useCompleteOnboarding } from "../hooks/use-complete-onboarding";
import { useCurrentUser } from "../hooks/use-current-user";
import { useForgetUser } from "../hooks/use-forget-user";
import { useLogout } from "../hooks/use-logout";
import { useUsernameAvailability } from "../hooks/use-username-availability";
import { LOGIN_PATH, ONBOARDING_PATH, safeNextPath } from "../model/auth-redirect";
import { accountRefusal, onboardingSubmitError, type AccountRefusal } from "../model/onboarding-errors";
import { suggestUsername } from "../model/username-suggestions";

export function OnboardingContainer() {
  const router = useRouter();
  const next = safeNextPath(useSearchParams().get("next"));
  const { user, isLoading, isError, refetch } = useCurrentUser();
  const onboarding = useCompleteOnboarding();
  const dateOfBirth = useAddDateOfBirth();
  const keepAccount = useKeepAccount();
  const logout = useLogout();
  const forgetUser = useForgetUser();
  const [refusal, setRefusal] = useState<AccountRefusal | null>(null);
  // Only rendered after the session loads on the client, so a random default can't mismatch SSR.
  const [defaultUsername] = useState(suggestUsername);
  const [username, setUsername] = useState(defaultUsername);
  const availability = useUsernameAvailability(username);

  // "Back to Sign In" handles its own redirect after logging out.
  const isLeaving = logout.isPending || logout.isSuccess;
  const isSignedOut = !isLoading && !isError && !user && !isLeaving && !refusal;
  const isAlreadyOnboarded = Boolean(user && !user.needs_onboarding && !onboarding.isPending);

  useEffect(() => {
    if (isSignedOut) {
      router.replace(`${LOGIN_PATH}?next=${encodeURIComponent(ONBOARDING_PATH)}`);
    } else if (isAlreadyOnboarded) {
      router.replace(next);
    }
  }, [isSignedOut, isAlreadyOnboarded, next, router]);

  const answer = async (save: () => Promise<unknown>) => {
    try {
      await save();
      return null; // The effect above redirects once the user is marked as onboarded.
    } catch (error) {
      const refused = accountRefusal(error);
      if (!refused) return onboardingSubmitError(error);
      // Together, so that being signed out doesn't lead to the login page before this is read.
      setRefusal(refused);
      forgetUser();
      return null;
    }
  };

  if (refusal) {
    return (
      <AuthPageShell>
        <AccountRefusedCard refusal={refusal} />
      </AuthPageShell>
    );
  }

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
  const logOut = () => logout.mutate(undefined, { onSuccess: () => router.replace(LOGIN_PATH) });
  const backToSignIn = (
    <BackToSignInButton isPending={logout.isPending} onClick={logOut} />
  );

  if (user.erased_from) {
    return (
      <AuthPageShell>
        <KeepAccountCard
          erasedFrom={user.erased_from}
          error={keepAccount.isError ? onboardingSubmitError(keepAccount.error).message : null}
          isKeeping={keepAccount.isPending}
          isLoggingOut={logout.isPending}
          onKeep={() => keepAccount.mutate()}
          onLogout={logOut}
        />
      </AuthPageShell>
    );
  }

  if (user.needs_only_date_of_birth) {
    return (
      <AuthPageShell headerAction={backToSignIn}>
        <DateOfBirthForm
          isSaving={dateOfBirth.isPending}
          onSubmit={(values) => answer(() => dateOfBirth.mutateAsync(values))}
        />
      </AuthPageShell>
    );
  }

  return (
    <AuthPageShell headerAction={backToSignIn}>
      <OnboardingForm
        email={user.email}
        defaultUsername={defaultUsername}
        availability={availability}
        isSaving={onboarding.isPending || onboarding.isSuccess}
        onUsernameChange={setUsername}
        onSubmit={(values) => answer(() => onboarding.mutateAsync(values))}
      />
    </AuthPageShell>
  );
}
