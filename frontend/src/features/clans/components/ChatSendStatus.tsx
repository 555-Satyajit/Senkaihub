import { Button } from "@/components/ui/button";

interface ChatSendStatusProps {
  /** Why the message wasn't sent, or null while it is under way. */
  error: string | null;
  onRetry: () => void;
  onDiscard: () => void;
}

export function ChatSendStatus({ error, onRetry, onDiscard }: ChatSendStatusProps) {
  if (error === null) return <p className="text-xs text-muted-foreground">Sending…</p>;
  return (
    <div className="flex flex-wrap items-center justify-end gap-x-2 gap-y-1">
      <p role="alert" className="text-xs text-destructive">
        Not sent. {error}
      </p>
      <Button type="button" variant="outline" size="sm" onClick={onRetry}>
        Retry
      </Button>
      <Button type="button" variant="ghost" size="sm" onClick={onDiscard}>
        Remove
      </Button>
    </div>
  );
}
