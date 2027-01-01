import { describe, expect, it } from "vitest";
import { messageLength, messageParts } from "./message-text";

const links = (body: string) =>
  messageParts(body).flatMap(({ text, href }) => (href ? [text] : []));

describe("messageParts", () => {
  it("links http and https addresses and keeps the rest as it was", () => {
    const body = "see https://example.com/a?b=1, or http://example.org.";
    expect(links(body)).toEqual(["https://example.com/a?b=1", "http://example.org"]);
    expect(messageParts(body).map(({ text }) => text).join("")).toBe(body);
  });

  it("links nothing else", () => {
    for (const body of [
      "javascript:alert(1)",
      "data:text/html,<script>alert(1)</script>",
      "ftp://example.com",
      "example.com",
      "https://",
      '<a href="javascript:alert(1)">x</a>',
    ]) {
      expect(links(body)).toEqual([]);
      expect(messageParts(body).map(({ text }) => text).join("")).toBe(body);
    }
  });

  it("keeps a bracket that is part of the address", () => {
    expect(links("(https://example.com/Bleach_(manga))")).toEqual([
      "https://example.com/Bleach_(manga)",
    ]);
  });
});

it("counts an emoji as one character, as the server does", () => {
  expect(messageLength("ok 🔥")).toBe(4);
});
