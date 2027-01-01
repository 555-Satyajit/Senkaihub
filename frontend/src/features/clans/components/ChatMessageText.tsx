import { Fragment } from "react";
import { messageParts } from "../model/message-text";

/** A message as plain text. Nothing in it is ever treated as HTML. */
export function ChatMessageText({ body }: { body: string }) {
  return messageParts(body).map((part, index) =>
    part.href ? (
      <a
        key={index}
        href={part.href}
        target="_blank"
        rel="noopener noreferrer nofollow"
        className="underline underline-offset-2 hover:no-underline"
      >
        {part.text}
      </a>
    ) : (
      <Fragment key={index}>{part.text}</Fragment>
    ),
  );
}
