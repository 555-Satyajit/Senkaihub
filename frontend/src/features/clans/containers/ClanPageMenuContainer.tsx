"use client";

import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { Flag, LogOut, MoreHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useCurrentUser } from "@/features/auth";
import { ReportClanDialogContainer } from "@/features/report";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { runClanAction, useLeaveClan } from "../hooks/use-clan-actions";
import type { ClanDetails } from "../model/clan";
import type { ClanConfirmation } from "../model/clan-confirmation";

/** Banner overflow menu: leaving (for members) and reporting. */
export function ClanPageMenuContainer({
  slug,
  clan,
  triggerClassName,
}: {
  slug: string;
  clan?: ClanDetails;
  triggerClassName?: string;
}) {
  const router = useRouter();
  const { user } = useCurrentUser();
  const leave = useLeaveClan(slug);
  const [isReporting, setIsReporting] = useState(false);
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  if (!user) return null;

  const isMember = Boolean(clan?.viewer.role);
  const isLast = clan?.member_count === 1;
  const askToLeave = () => {
    if (!clan) return;
    setConfirmation({
      title: `Leave ${clan.name}?`,
      text: isLast
        ? "You're the only member, so the clan is disbanded when you leave."
        : "You can join another clan afterwards.",
      confirmLabel: isLast ? "Leave and disband" : "Leave",
      onConfirm: () =>
        runClanAction(async () => {
          await leave.mutateAsync();
          if (isLast) router.push("/clans");
        }, `You left ${clan.name}.`),
    });
  };

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger
          render={
            <Button
              ref={triggerRef}
              variant={triggerClassName ? "secondary" : "outline"}
              size={triggerClassName ? "icon-sm" : "icon-lg"}
              aria-label="Clan options"
              className={triggerClassName}
            />
          }
        >
          <MoreHorizontal aria-hidden="true" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-44">
          {isMember && (
            <>
              <DropdownMenuItem
                variant="destructive"
                disabled={leave.isPending}
                onClick={askToLeave}
              >
                <LogOut aria-hidden="true" />
                Leave clan
              </DropdownMenuItem>
              <DropdownMenuSeparator />
            </>
          )}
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
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </>
  );
}
