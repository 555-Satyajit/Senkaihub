import type { ReactNode, RefObject } from "react";
import Link from "next/link";
import { ArrowDown } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { displayName } from "../model/clan-labels";
import type { ChatEntry, MessageGroup } from "../model/message-groups";

interface ChatMessageListProps {
  roomName: string;
  groups: MessageGroup[];
  /** The viewer, whose own messages stand on the right. */
  username: string;
  renderEntry: (entry: ChatEntry, isFirstInGroup: boolean) => ReactNode;
  hasOlder: boolean;
  isLoadingOlder: boolean;
  isOlderError: boolean;
  onLoadOlder: () => void;
  listRef: RefObject<HTMLDivElement | null>;
  contentRef: RefObject<HTMLDivElement | null>;
  onScroll: () => void;
  /** Arrived while the reader was further up. */
  newCount: number;
  onShowNew: () => void;
  /** Instead of messages, while there are none. */
  emptyText?: string;
}

function olderLabel(isLoading: boolean, isError: boolean): string {
  if (isLoading) return "Loading…";
  return isError ? "Couldn't load them. Try again" : "Load older messages";
}

/** The conversation, by day and by person, oldest first. */
export function ChatMessageList({
  roomName,
  groups,
  username,
  renderEntry,
  hasOlder,
  isLoadingOlder,
  isOlderError,
  onLoadOlder,
  listRef,
  contentRef,
  onScroll,
  newCount,
  onShowNew,
  emptyText,
}: ChatMessageListProps) {
  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
      <div
        ref={listRef}
        onScroll={onScroll}
        tabIndex={0}
        role="region"
        aria-label={`Messages in ${roomName}`}
        className="custom-scrollbar relative min-h-0 flex-1 overflow-y-auto overscroll-contain outline-none [overflow-anchor:none] focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <div ref={contentRef} className="mx-auto flex w-full max-w-3xl flex-col gap-3 px-3 py-4 sm:px-5">
          {hasOlder && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              disabled={isLoadingOlder}
              onClick={onLoadOlder}
              className="self-center"
            >
              {olderLabel(isLoadingOlder, isOlderError)}
            </Button>
          )}
          {emptyText && (
            <p className="py-8 text-center text-sm text-muted-foreground">{emptyText}</p>
          )}
          {groups.map((group) => {
            const isOwn = group.author.username === username;
            const name = displayName(group.author);
            return (
              <div key={group.key} className="flex flex-col gap-3">
                {group.day && (
                  <h4 className="mx-auto rounded-full bg-secondary/80 px-3 py-1 text-center text-[11px] font-medium text-muted-foreground">
                    {group.day}
                  </h4>
                )}
                <div className="flex items-start gap-2">
                  {!isOwn && (
                    <Link
                      href={`/profile/${group.author.username}`}
                      aria-label={`View ${name}'s profile`}
                      className="mt-0.5 shrink-0"
                    >
                      <Avatar className="size-8 rounded-full ring-1 ring-border/70">
                        <AvatarImage src={group.author.avatar_url} alt="" />
                        <AvatarFallback className="text-xs font-bold">
                          {name.slice(0, 1).toUpperCase()}
                        </AvatarFallback>
                      </Avatar>
                    </Link>
                  )}
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    {group.entries.map((entry, index) => renderEntry(entry, index === 0))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
      {newCount > 0 && (
        <Button
          type="button"
          size="sm"
          onClick={onShowNew}
          className="absolute bottom-2 left-1/2 -translate-x-1/2 shadow-lg"
        >
          <ArrowDown aria-hidden="true" />
          New messages
        </Button>
      )}
    </div>
  );
}
