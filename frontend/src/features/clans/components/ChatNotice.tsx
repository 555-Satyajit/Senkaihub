import type { ReactNode } from "react";

/** In place of the composer, when the viewer can read but not write. */
export function ChatNotice({ children }: { children: ReactNode }) {
  return (
    <p
      role="status"
      className="rounded-lg border border-border/60 px-3 py-2.5 text-center text-sm text-muted-foreground"
    >
      {children}
    </p>
  );
}
