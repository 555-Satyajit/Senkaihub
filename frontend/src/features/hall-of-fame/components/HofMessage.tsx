import type { ReactNode } from "react";
import { Trophy } from "lucide-react";
import { Button } from "@/components/ui/button";

/** A centered notice in place of winners, with an optional way on. */
export function HofMessage({
  title,
  children,
  actionLabel,
  onAction,
  isError = false,
}: {
  title: string;
  children?: ReactNode;
  actionLabel?: string;
  onAction?: () => void;
  isError?: boolean;
}) {
  return (
    <div
      role={isError ? "alert" : undefined}
      className="flex flex-col items-center gap-3 px-4 py-16 text-center"
    >
      <Trophy aria-hidden="true" className="size-8 text-muted-foreground" />
      <p className="font-heading text-base font-bold text-foreground">{title}</p>
      {children && <p className="max-w-md text-sm text-muted-foreground">{children}</p>}
      {actionLabel && (
        <Button type="button" variant="outline" size="sm" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </div>
  );
}
