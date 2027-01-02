import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "long" });

interface KeepAccountCardProps {
  /** ISO time from which the account can't be kept any more. */
  erasedFrom: string;
  /** Why keeping it failed. */
  error: string | null;
  isKeeping: boolean;
  isLoggingOut: boolean;
  onKeep: () => void;
  onLogout: () => void;
}

/** Shown after signing in to an account that waits to be erased. */
export function KeepAccountCard({
  erasedFrom,
  error,
  isKeeping,
  isLoggingOut,
  onKeep,
  onLogout,
}: KeepAccountCardProps) {
  const isBusy = isKeeping || isLoggingOut;
  return (
    <Card className="w-full max-w-md border border-border/80 p-6 sm:p-8 shadow-2xl">
      <CardContent className="p-0 flex flex-col items-center gap-4 text-center">
        <h1 className="text-2xl font-bold tracking-tight text-balance text-foreground">
          Your account will be erased on {DAY.format(new Date(erasedFrom))}
        </h1>
        <p className="text-sm text-muted-foreground">
          You asked us to delete it, so nobody can see it now. Keep it, and everything comes back
          as it was.
        </p>
        {error && (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        )}
        <div className="flex w-full flex-col gap-2">
          <Button type="button" disabled={isBusy} onClick={onKeep}>
            {isKeeping ? "Keeping your account…" : "Keep my account"}
          </Button>
          <Button type="button" variant="outline" disabled={isBusy} onClick={onLogout}>
            Log out
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
