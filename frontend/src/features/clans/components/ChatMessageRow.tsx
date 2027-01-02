import type { ReactNode } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { displayName } from "../model/clan-labels";
import { messageTime, type ChatEntry } from "../model/message-groups";
import { ChatMessageText } from "./ChatMessageText";

interface ChatMessageRowProps {
  entry: ChatEntry;
  isOwn: boolean;
  /** Show sender name at the top of the first bubble in another member's group. */
  showAuthor?: boolean;
  /** Somebody the viewer blocked wrote it: `onShow` opens it. Missing for everybody else. */
  onShow?: () => void;
  /** The same for the message it quotes, which opens together with this one. */
  isQuoteHidden?: boolean;
  /** Scroll to and briefly highlight the quoted message when tapped. */
  onJumpToQuote?: (messageId: number) => void;
  /** Reply, report and the like. */
  actions?: ReactNode;
  /** Under the text of a message that is still being sent, or wasn't. */
  status?: ReactNode;
}

/** One WhatsApp-style group chat bubble with sender header, tappable reply card, and timestamp. */
export function ChatMessageRow({
  entry,
  isOwn,
  showAuthor = false,
  onShow,
  isQuoteHidden = false,
  onJumpToQuote,
  actions,
  status,
}: ChatMessageRowProps) {
  const { quote } = entry;
  const body = "message" in entry ? entry.message.body : entry.outgoing.body;
  const senderName = displayName(entry.author);
  const time = messageTime(entry.at);

  return (
    <div
      data-message-id={"message" in entry ? entry.message.id : undefined}
      className={`group/message flex flex-col gap-1 rounded-[10px] px-1 py-0.5 transition-colors duration-500 ${isOwn ? "items-end" : "items-start"}`}
    >
      <div className={`flex max-w-full items-center gap-1 ${isOwn ? "flex-row-reverse" : ""}`}>
        <div
          className={`min-w-[88px] max-w-[82%] rounded-[14px] px-3 py-2 text-sm leading-relaxed wrap-anywhere whitespace-pre-wrap sm:max-w-[70%] ${
            isOwn
              ? "rounded-tr-[4px] bg-[color-mix(in_oklch,var(--primary),var(--background)_26%)] text-primary-foreground"
              : "rounded-tl-[4px] border border-border/60 bg-card text-foreground"
          }`}
        >
          {showAuthor && (
            <Link
              href={`/profile/${entry.author.username}`}
              className="mb-0.5 block truncate text-xs font-semibold text-foreground/90 hover:underline"
            >
              {senderName}
            </Link>
          )}

          {quote && !onShow && (
            <button
              type="button"
              onClick={() => onJumpToQuote?.(quote.id)}
              className={`mb-1.5 flex w-full cursor-pointer items-stretch overflow-hidden rounded-[6px] text-left text-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                isOwn
                  ? "bg-background/20 text-primary-foreground/85 hover:bg-background/30"
                  : "bg-secondary/75 text-muted-foreground hover:bg-secondary"
              }`}
            >
              <span
                aria-hidden="true"
                className={`w-[3px] shrink-0 ${isOwn ? "bg-primary-foreground/80" : "bg-primary"}`}
              />
              <span className="min-w-0 flex-1 px-2 py-1.5">
                <span
                  className={`block truncate font-semibold ${
                    isOwn ? "text-primary-foreground" : "text-foreground"
                  }`}
                >
                  {displayName(quote.author)}
                </span>
                <span className="line-clamp-2">
                  {isQuoteHidden
                    ? "Message from a blocked account"
                    : (quote.body ?? "Message deleted")}
                </span>
              </span>
            </button>
          )}

          <div className="flex flex-wrap items-end justify-between gap-x-3 gap-y-0.5">
            <span className="min-w-0 flex-1">
              {onShow ? (
                <span className="flex flex-wrap items-center gap-x-2 text-muted-foreground italic">
                  Message from a blocked account
                  <Button
                    type="button"
                    variant="link"
                    size="sm"
                    onClick={onShow}
                    className="h-auto p-0 not-italic"
                  >
                    Show
                  </Button>
                </span>
              ) : body === null ? (
                <span
                  className={
                    isOwn ? "italic text-primary-foreground/75" : "italic text-muted-foreground"
                  }
                >
                  Message deleted
                </span>
              ) : (
                <ChatMessageText body={body} />
              )}
            </span>
            <time
              dateTime={entry.at}
              className={`ml-auto shrink-0 self-end text-[10px] leading-none tabular-nums ${
                isOwn ? "text-primary-foreground/75" : "text-muted-foreground"
              }`}
            >
              {time}
            </time>
          </div>
        </div>

        {actions && (
          <div className="flex shrink-0 items-center pointer-fine:opacity-0 pointer-fine:group-hover/message:opacity-100 pointer-fine:focus-within:opacity-100 pointer-fine:has-data-popup-open:opacity-100">
            {actions}
          </div>
        )}
      </div>
      {status}
    </div>
  );
}
