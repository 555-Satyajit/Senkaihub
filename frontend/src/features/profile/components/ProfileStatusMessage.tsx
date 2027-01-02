import type { ReactNode } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";

interface ProfileStatusMessageProps {
  message: string;
  onRetry?: () => void;
  signInHref?: string;
  action?: ReactNode;
}

/** Full-width notice shown instead of a profile: private, blocked, missing, failed to load, or signed out. */
export function ProfileStatusMessage({ message, onRetry, signInHref, action }: ProfileStatusMessageProps) {
  return (
    <div className="w-full max-w-[1100px] mx-auto py-16 flex flex-col items-center gap-4 text-center">
      <p className="text-muted-foreground">{message}</p>
      {onRetry && (
        <Button type="button" variant="secondary" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
      {signInHref && (
        <Button variant="secondary" size="sm" render={<Link href={signInHref} />} nativeButton={false}>
          Sign in
        </Button>
      )}
      {action}
    </div>
  );
}
