"use client";

import { useRef, useState } from "react";
import { Flag, MoreHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useCurrentUser } from "@/features/auth";
import { ReportClanDialogContainer } from "@/features/report";

/** What else one can do on a clan's page. Reporting needs an account. */
export function ClanPageMenuContainer({ slug }: { slug: string }) {
  const { user } = useCurrentUser();
  const [isReporting, setIsReporting] = useState(false);
  const triggerRef = useRef<HTMLButtonElement>(null);

  if (!user) return null;
  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={<Button ref={triggerRef} variant="outline" size="icon-lg" aria-label="Clan options" />}
        >
          <MoreHorizontal aria-hidden="true" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-44">
          <DropdownMenuItem variant="destructive" onClick={() => setIsReporting(true)}>
            <Flag aria-hidden="true" />
            Report clan
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <ReportClanDialogContainer
        clanSlug={slug}
        open={isReporting}
        onOpenChange={setIsReporting}
        returnFocusRef={triggerRef}
      />
    </>
  );
}
