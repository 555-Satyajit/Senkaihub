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
      className="flex flex-col gap-2"
    >
      {replyTo && (
        <div className="flex items-center gap-2 rounded-lg bg-secondary/60 py-1 pr-1 pl-3">
          <p className="min-w-0 flex-1 truncate text-xs text-muted-foreground">
            Replying to{" "}
            <span className="font-semibold text-foreground">{displayName(replyTo.author)}</span>:{" "}
            {replyTo.body ?? "message deleted"}
          </p>
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Cancel the reply"
            onClick={onCancelReply}
          >
            <X aria-hidden="true" />
          </Button>
        </div>
      )}
      <div className="flex items-end gap-2">
        <Textarea
          ref={inputRef}
          value={text}
          rows={1}
          aria-label={`Message ${roomName}`}
          aria-invalid={isTooLong || undefined}
          aria-describedby={length >= MESSAGE_COUNT_FROM ? `${id}-count` : undefined}
          placeholder={`Message ${roomName}`}
          enterKeyHint="send"
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            // While a Japanese or Chinese word is being composed, Enter picks the word.
            if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
            event.preventDefault();
            send();
          }}
          className="max-h-36 min-h-10 resize-none"
        />
        <Button type="submit" size="icon-lg" disabled={!canSend} aria-label="Send">
          <Send aria-hidden="true" />
        </Button>
      </div>
      {length >= MESSAGE_COUNT_FROM && (
        <p
          id={`${id}-count`}
          className={`text-xs tabular-nums ${isTooLong ? "text-destructive" : "text-muted-foreground"}`}
        >
          {length} of {MESSAGE_MAX} characters
        </p>
      )}
    </form>
  );
}
