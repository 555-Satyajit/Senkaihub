import { Button } from "@/components/ui/button";

/** In place of the focus tags when they couldn't be loaded. */
export function ClanFocusProblem({ onRetry }: { onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-2 text-xs text-foreground">
      <span>We couldn&apos;t load the focus tags.</span>
      <Button type="button" variant="outline" size="sm" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
