"use client";

import { useEffect } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AuthPageShell } from "../components/AuthPageShell";
import { AuthStatusCard } from "../components/AuthStatusCard";
import { LoginFormCard } from "../components/LoginFormCard";
import { useCurrentUser } from "../hooks/use-current-user";
import { useGoogleSignIn } from "../hooks/use-google-sign-in";
import { postSignInPath, signInErrorMessage } from "../model/auth-redirect";

const guestLink = (
  <Link
    href="/feed"
    className="text-xs font-medium text-muted-foreground hover:text-foreground transition-colors px-3 py-2 rounded-lg border border-border/80 hover:bg-secondary/60"
  >
    Explore as guest
  </Link>
);

export function LoginContainer() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const next = searchParams.get("next");
  const { user, isLoading, isError } = useCurrentUser();
  const google = useGoogleSignIn();

  // Google sends the user back here; signed-in users move on to onboarding or `next`.
  useEffect(() => {
    if (user) router.replace(postSignInPath(user, next));
  }, [user, next, router]);

  if (isLoading || user) {
    return (
      <AuthPageShell>
        <AuthStatusCard message={user ? "Signing you in…" : "Checking your session…"} />
      </AuthPageShell>
    );
  }

  const errorMessage =
    google.error ??
    signInErrorMessage(searchParams.get("error")) ??
    (isError ? "We can't reach SenkaiHub right now. Please try again in a moment." : null);

  return (
    <AuthPageShell headerAction={guestLink}>
      <LoginFormCard
        onGoogleSignIn={() => google.start(next)}
        isRedirecting={google.isRedirecting}
        errorMessage={errorMessage}
      />
    </AuthPageShell>
  );
}
