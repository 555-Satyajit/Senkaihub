"use client";

import { useId, useState, type RefObject } from "react";
import { Send, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { ChatQuote } from "../model/clan";
import { displayName } from "../model/clan-labels";
import { MESSAGE_COUNT_FROM, MESSAGE_MAX, messageLength } from "../model/message-text";

interface ChatComposerProps {
  roomName: string;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  replyTo: ChatQuote | null;
  onCancelReply: () => void;
  onSend: (body: string) => void;
}

/** Where a message is written. Enter sends it, Shift and Enter starts a new line. */
export function ChatComposer({
  roomName,
  inputRef,
  replyTo,
  onCancelReply,
  onSend,
}: ChatComposerProps) {
  const id = useId();
  const [text, setText] = useState("");
  const length = messageLength(text.trim());
  const isTooLong = length > MESSAGE_MAX;
  const canSend = length > 0 && !isTooLong;

  const send = () => {
    if (!canSend) return;
    onSend(text.trim());
    setText("");
    inputRef.current?.focus();
  };

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        send();
      }}
      className="flex shrink-0 flex-col bg-background px-3 py-2.5 pb-[calc(0.625rem+env(safe-area-inset-bottom,0px))] sm:px-4"
    >
      {replyTo && (
        <div className="mb-2 flex items-center gap-2 rounded-full bg-secondary/50 py-1 pr-1.5 pl-3.5 text-xs">
          <p className="min-w-0 flex-1 truncate text-muted-foreground">
            <span className="font-semibold text-foreground">{displayName(replyTo.author)}</span>
            <span aria-hidden="true"> · </span>
            {replyTo.body ?? "Message deleted"}
          </p>
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            aria-label="Cancel the reply"
            onClick={onCancelReply}
            className="shrink-0 rounded-full text-muted-foreground hover:text-foreground"
          >
            <X aria-hidden="true" className="size-3.5" />
          </Button>
        </div>
      )}

      <div className="flex items-end gap-2.5">
        <div className="flex min-h-10 min-w-0 flex-1 items-center rounded-[20px] bg-secondary/80 px-4 py-2 transition-colors focus-within:bg-secondary">
          <Textarea
            ref={inputRef}
            value={text}
            rows={1}
            aria-label={`Message ${roomName}`}
            aria-invalid={isTooLong || undefined}
            aria-describedby={length >= MESSAGE_COUNT_FROM ? `${id}-count` : undefined}
            placeholder={replyTo ? "Reply…" : "Type a message"}
            enterKeyHint="send"
            onChange={(event) => setText(event.target.value)}
            onKeyDown={(event) => {
              // While a Japanese or Chinese word is being composed, Enter picks the word.
              if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
              event.preventDefault();
              send();
            }}
            className="custom-scrollbar max-h-[60px] min-h-5 w-full resize-none overflow-y-auto rounded-none border-0 bg-transparent p-0 text-sm leading-5 break-words text-foreground shadow-none placeholder:text-muted-foreground/75 focus-visible:border-0 focus-visible:ring-0 dark:bg-transparent"
          />
        </div>

        <Button
          type="submit"
          disabled={!canSend}
          aria-label="Send"
          style={canSend ? { background: "var(--gradient-btn)" } : undefined}
          className={
            canSend
              ? "size-10 shrink-0 rounded-full border-0 p-0 text-primary-foreground shadow-sm transition-transform active:scale-95"
              : "size-10 shrink-0 rounded-full border-0 bg-secondary/60 p-0 text-muted-foreground opacity-60"
          }
        >
          <Send aria-hidden="true" className="-ml-0.5 size-4" />
        </Button>
      </div>

      {length >= MESSAGE_COUNT_FROM && (
        <p
          id={`${id}-count`}
          className={`mt-1 px-4 text-xs tabular-nums ${isTooLong ? "text-destructive" : "text-muted-foreground"}`}
        >
          {length} of {MESSAGE_MAX} characters
        </p>
      )}
    </form>
  );
}
