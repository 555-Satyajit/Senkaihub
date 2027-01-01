import type { ReactNode } from "react";
import type { ChatEntry } from "../model/message-groups";
import { displayName } from "../model/clan-labels";
import { ChatMessageText } from "./ChatMessageText";

interface ChatMessageRowProps {
  entry: ChatEntry;
  isOwn: boolean;
  /** Reply, report and the like. */
  actions?: ReactNode;
  /** Under the text of a message that is still being sent, or wasn't. */
  status?: ReactNode;
}

/** One message: what it answers, its text, and what can be done with it. */
export function ChatMessageRow({ entry, isOwn, actions, status }: ChatMessageRowProps) {
  const { quote } = entry;
  const body = "message" in entry ? entry.message.body : entry.outgoing.body;
  return (
    <div
      data-message-id={"message" in entry ? entry.message.id : undefined}
      className={`group/message flex flex-col gap-1 ${isOwn ? "items-end" : "items-start"}`}
    >
      <div className={`flex max-w-full items-start gap-1 ${isOwn ? "flex-row-reverse" : ""}`}>
        <div
          className={`min-w-0 max-w-prose rounded-lg border px-3 py-2 text-sm wrap-anywhere whitespace-pre-wrap text-foreground ${
            isOwn ? "border-primary/30 bg-primary/15" : "border-border/60 bg-secondary/60"
          }`}
        >
          {quote && (
            <blockquote className="mb-1.5 border-l-2 border-border pl-2 text-xs text-muted-foreground">
              <span className="block font-semibold">{displayName(quote.author)}</span>
              <span className="line-clamp-2">{quote.body ?? "Message deleted"}</span>
            </blockquote>
          )}
          {body === null ? (
            <span className="text-muted-foreground italic">Message deleted</span>
          ) : (
            <ChatMessageText body={body} />
          )}
        </div>
        {actions && (
          <div className="flex shrink-0 pointer-fine:opacity-0 pointer-fine:group-hover/message:opacity-100 pointer-fine:focus-within:opacity-100 pointer-fine:has-data-popup-open:opacity-100">
            {actions}
          </div>
        )}
      </div>
      {status}
    </div>
  );
}
