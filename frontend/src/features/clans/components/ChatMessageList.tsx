import type { ReactNode, RefObject } from "react";
import { ArrowDown } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { displayName } from "../model/clan-labels";
import { messageTime, type ChatEntry, type MessageGroup } from "../model/message-groups";

interface ChatMessageListProps {
  roomName: string;
  groups: MessageGroup[];
  /** The viewer, whose own messages stand on the right. */
  username: string;
  renderEntry: (entry: ChatEntry) => ReactNode;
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
        className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain rounded-lg outline-none [overflow-anchor:none] focus-visible:ring-3 focus-visible:ring-ring/50"
      >
        <div ref={contentRef} className="flex flex-col gap-4 px-1 py-3">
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
              <div key={group.key} className="flex flex-col gap-4">
                {group.day && (
                  <h4 className="text-center text-xs font-semibold text-muted-foreground">
                    {group.day}
                  </h4>
                )}
                <div className="flex gap-2.5">
                  {!isOwn && (
                    <Avatar>
                      <AvatarImage src={group.author.avatar_url} alt="" />
                      <AvatarFallback>{name.slice(0, 1).toUpperCase()}</AvatarFallback>
                    </Avatar>
                  )}
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    <p
                      className={`flex min-w-0 items-baseline gap-2 text-xs text-muted-foreground ${
                        isOwn ? "justify-end" : ""
                      }`}
                    >
                      <span
                        className={isOwn ? "sr-only" : "truncate font-semibold text-foreground"}
                      >
                        {name}
                      </span>
                      <time dateTime={group.at} className="shrink-0">
                        {messageTime(group.at)}
                      </time>
                    </p>
                    {group.entries.map(renderEntry)}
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
