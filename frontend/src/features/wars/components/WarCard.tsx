import type { ReactNode } from "react";
import { Card } from "@/components/ui/card";

/** One block of the war screens, with its heading. */
export function WarCard({
  title,
  aside,
  flat = false,
  children,
}: {
  title: string;
  aside?: ReactNode;
  flat?: boolean;
  children: ReactNode;
}) {
  if (flat) {
    return (
      <section className="flex min-w-0 flex-col gap-3 border-t border-border/50 pt-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-heading text-sm font-bold tracking-tight text-foreground">{title}</h2>
          {aside}
        </div>
        {children}
      </section>
    );
  }
  return (
    <Card className="min-w-0 gap-4 rounded-[14px] border border-border/60 bg-card p-4 ring-0 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/40 pb-3">
        <h2 className="font-heading text-base font-bold tracking-tight text-foreground">{title}</h2>
        {aside}
      </div>
      {children}
    </Card>
  );
}
