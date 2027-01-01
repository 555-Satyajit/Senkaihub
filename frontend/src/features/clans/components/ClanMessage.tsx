import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";

interface ClanMessageProps {
  title: string;
  text?: string;
  /** Set for a failure: it is announced, and the button tries again. */
  onRetry?: () => void;
  action?: ReactNode;
}

/** Shown where a list or page would be: empty, failed, or not built yet. */
export function ClanMessage({ title, text, onRetry, action }: ClanMessageProps) {
  return (
    <div
      role={onRetry ? "alert" : undefined}
      className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-border/60 px-4 py-12 text-center"
    >
      <p className="font-heading text-base font-bold text-foreground">{title}</p>
      {text && <p className="max-w-prose text-sm text-muted-foreground">{text}</p>}
      {onRetry && (
        <Button type="button" variant="outline" onClick={onRetry}>
          Try again
        </Button>
      )}
      {action}
    </div>
  );
}
