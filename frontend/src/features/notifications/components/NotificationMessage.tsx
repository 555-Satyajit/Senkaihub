import type { ReactNode } from "react";
import { BellOff } from "lucide-react";
import { Button } from "@/components/ui/button";

interface NotificationMessageProps {
  title: string;
  /** Set for a failure: it is announced, and the button tries again. */
  onRetry?: () => void;
  action?: ReactNode;
}

/** Shown in place of the list: nothing there, failed, or signed out. */
export function NotificationMessage({ title, onRetry, action }: NotificationMessageProps) {
  return (
    <div
      role={onRetry ? "alert" : undefined}
      className="flex flex-col items-center gap-3 px-4 py-12 text-center text-sm font-medium text-muted-foreground"
    >
      <BellOff aria-hidden="true" className="size-6" />
      <p>{title}</p>
      {onRetry && (
        <Button type="button" variant="outline" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
      {action}
    </div>
  );
}
