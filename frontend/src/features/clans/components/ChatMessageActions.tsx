"use client";

import { MoreHorizontal, Reply } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { ChatMessage, MuteHours } from "../model/clan";
import { displayName } from "../model/clan-labels";
import type { MessageRights } from "../model/message-rights";
import { MUTE_LENGTHS } from "../model/mute";

interface ChatMessageActionsProps {
  message: ChatMessage;
  rights: MessageRights;
  /** Missing while the viewer can't write. */
  onReply?: () => void;
  onDelete: () => void;
  onReport: () => void;
  /** Null allows them to write again. */
  onMute: (hours: MuteHours | null) => void;
}

/** What can be done with one message. */
export function ChatMessageActions({
  message,
  rights,
  onReply,
  onDelete,
  onReport,
  onMute,
}: ChatMessageActionsProps) {
  const name = displayName(message.author);
  const isModerating = rights.canMute || rights.canUnmute;
  return (
    <>
      {onReply && (
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label={`Reply to ${name}`}
          onClick={onReply}
          className="rounded-full text-muted-foreground hover:text-foreground"
        >
          <Reply aria-hidden="true" className="size-3.5" />
        </Button>
      )}
      <DropdownMenu>
        <DropdownMenuTrigger
          render={
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              aria-label={`More for the message from ${name}`}
              className="rounded-full text-muted-foreground hover:text-foreground"
            />
          }
        >
          <MoreHorizontal aria-hidden="true" className="size-3.5" />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-56">
          {rights.canReport && <DropdownMenuItem onClick={onReport}>Report</DropdownMenuItem>}
          {rights.canMute &&
            MUTE_LENGTHS.map(({ hours, label }) => (
              <DropdownMenuItem key={hours} onClick={() => onMute(hours)}>
                Mute {name} for {label}
              </DropdownMenuItem>
            ))}
          {rights.canUnmute && (
            <DropdownMenuItem onClick={() => onMute(null)}>Unmute {name}</DropdownMenuItem>
          )}
          {rights.canDelete && (rights.canReport || isModerating) && <DropdownMenuSeparator />}
          {rights.canDelete && (
            <DropdownMenuItem variant="destructive" onClick={onDelete}>
              Delete
            </DropdownMenuItem>
          )}
        </DropdownMenuContent>
      </DropdownMenu>
    </>
  );
}
