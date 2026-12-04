import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

interface AuthStatusCardProps {
  message: string;
  /** When set, the card shows an error with a retry button instead of a spinner. */
  onRetry?: () => void;
}

export function AuthStatusCard({ message, onRetry }: AuthStatusCardProps) {
  return (
    <Card className="w-full max-w-sm border border-border/80 p-8 shadow-2xl">
      <CardContent className="p-0 flex flex-col items-center gap-4 text-center">
        {onRetry ? (
          <>
            <p role="alert" className="text-sm text-foreground">
              {message}
            </p>
            <Button type="button" variant="outline" onClick={onRetry}>
              Try again
            </Button>
          </>
        ) : (
          <p role="status" className="flex items-center gap-3 text-sm text-muted-foreground">
            <Loader2 aria-hidden="true" className="size-4 animate-spin text-primary" />
            {message}
          </p>
        )}
      </CardContent>
    </Card>
  );
}
