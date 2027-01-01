import type { ReactNode } from "react";
import { Card } from "@/components/ui/card";

/** One block of the war screens, with its heading. */
export function WarCard({
  title,
  aside,
  children,
}: {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Card className="min-w-0 gap-4 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-heading text-base font-bold text-foreground">{title}</h2>
        {aside}
      </div>
      {children}
    </Card>
  );
}
