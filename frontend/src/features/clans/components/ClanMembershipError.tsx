import { Button } from "@/components/ui/button";

/** Takes the place of a join or create button when we can't tell whether the visitor has a clan. */
export function ClanMembershipError({ onRetry }: { onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-3 gap-y-2">
      <p className="text-sm text-muted-foreground">We couldn&apos;t check your clan.</p>
      <Button type="button" variant="outline" size="lg" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}
