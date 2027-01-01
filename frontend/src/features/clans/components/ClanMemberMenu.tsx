"use client";

import { MoreHorizontal } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { AssignableRole, ClanMember, RoleTitles } from "../model/clan";
import { displayName, roleTitle } from "../model/clan-labels";
import type { MemberActions } from "../model/member-actions";

export type MemberRemoval = "kick" | "ban" | "transfer";

interface ClanMemberMenuProps {
  member: ClanMember;
  actions: MemberActions;
  titles: RoleTitles;
  isBusy: boolean;
  onChangeRole: (role: AssignableRole) => void;
  /** These are confirmed first. */
  onAsk: (action: MemberRemoval) => void;
}

export function ClanMemberMenu({
  member,
  actions,
  titles,
  isBusy,
  onChangeRole,
  onAsk,
}: ClanMemberMenuProps) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            type="button"
            variant="ghost"
            size="icon-lg"
            disabled={isBusy}
            aria-label={`Manage ${displayName(member)}`}
          />
        }
      >
        <MoreHorizontal aria-hidden="true" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        {actions.roles.map((role) => (
          <DropdownMenuItem key={role} onClick={() => onChangeRole(role)}>
            Make {roleTitle(role, titles)}
          </DropdownMenuItem>
        ))}
        {actions.canTransfer && (
          <DropdownMenuItem onClick={() => onAsk("transfer")}>Hand over the clan</DropdownMenuItem>
        )}
        {(actions.roles.length > 0 || actions.canTransfer) && <DropdownMenuSeparator />}
        {actions.canKick && (
          <DropdownMenuItem variant="destructive" onClick={() => onAsk("kick")}>
            Kick
          </DropdownMenuItem>
        )}
        {actions.canBan && (
          <DropdownMenuItem variant="destructive" onClick={() => onAsk("ban")}>
            Ban
          </DropdownMenuItem>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
