import Link from "next/link";
import { Loader2 } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { AuthBrand } from "./AuthPageShell";
import { GoogleIcon } from "./GoogleIcon";

interface LoginFormCardProps {
  onGoogleSignIn: () => void;
  isRedirecting: boolean;
  errorMessage: string | null;
}

export function LoginFormCard({ onGoogleSignIn, isRedirecting, errorMessage }: LoginFormCardProps) {
  return (
    <Card className="w-full max-w-md border border-border/80 p-6 sm:p-8 shadow-2xl">
      <CardContent className="p-0 flex flex-col gap-6">
        <div className="flex flex-col items-center text-center gap-2">
          <AuthBrand size="lg" />
          <h1 className="text-2xl font-bold tracking-tight text-foreground mt-1">
            Join your clan
          </h1>
          <p className="text-sm text-muted-foreground">
            Sign in or create your account to unlock vaults, clan chat, and Clan Wars.
          </p>
        </div>

        {errorMessage && (
          <p
            role="alert"
            className="p-3 text-sm rounded-lg bg-destructive/15 border border-destructive/30 text-foreground"
          >
            {errorMessage}
          </p>
        )}

        <Button
          type="button"
          variant="outline"
          onClick={onGoogleSignIn}
          disabled={isRedirecting}
          className="w-full h-12 rounded-lg bg-secondary/40 hover:bg-secondary border-border/80 text-foreground font-medium text-sm gap-3"
        >
          {isRedirecting ? (
            <Loader2 aria-hidden="true" className="size-4 animate-spin text-primary" />
          ) : (
            <GoogleIcon size={18} />
          )}
          <span>{isRedirecting ? "Redirecting to Google…" : "Continue with Google"}</span>
        </Button>

        <p className="text-xs text-muted-foreground text-center leading-relaxed">
          New to SenkaiHub? Continuing with Google creates your account. You&apos;ll pick a
          username and avatar next.
        </p>

        <p className="text-xs text-muted-foreground text-center border-t border-border/40 pt-4">
          By continuing, you agree to our{" "}
          <Link href="/terms" className="text-foreground underline underline-offset-2 hover:text-primary">
            Terms of Service
          </Link>{" "}
          and{" "}
          <Link href="/privacy" className="text-foreground underline underline-offset-2 hover:text-primary">
            Privacy Policy
          </Link>
          .
        </p>
      </CardContent>
    </Card>
  );
}
