// @vitest-environment happy-dom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import type { ChatMessage } from "../model/clan";
import { ChatMessageRow } from "./ChatMessageRow";

afterEach(cleanup);

const person = (username: string) => ({ username, display_name: "", avatar_url: "" });
const message = {
  id: 2,
  room_id: 1,
  client_id: "c",
  author: person("kuro"),
  body: "something rude",
  reply_to: { id: 1, author: person("rin"), body: "the quoted text", deleted: false },
  created_at: "2027-01-01T10:00:00Z",
  deleted: false,
} satisfies ChatMessage;
const entry = {
  key: "2",
  author: message.author,
  at: message.created_at,
  quote: message.reply_to,
  message,
};

it("keeps a blocked person's message closed until it is opened", () => {
  const onShow = vi.fn();
  render(<ChatMessageRow entry={entry} isOwn={false} onShow={onShow} />);
  expect(screen.getByText(/Message from a blocked account/)).toBeTruthy();
  expect(screen.queryByText("something rude")).toBeNull();
  expect(screen.queryByText("the quoted text")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Show" }));
  expect(onShow).toHaveBeenCalledOnce();
});

it("hides only the quote when somebody else quotes them", () => {
  render(<ChatMessageRow entry={entry} isOwn={false} isQuoteHidden />);
  expect(screen.getByText("something rude")).toBeTruthy();
  expect(screen.queryByText("the quoted text")).toBeNull();
});
