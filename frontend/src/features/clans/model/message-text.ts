export const MESSAGE_MAX = 1000;
/** From here on the composer shows how many characters are used. */
export const MESSAGE_COUNT_FROM = 900;

/** Counted as the server does: an emoji may be one character, not two. */
export const messageLength = (text: string) => [...text].length;

export type TextPart = { text: string; href?: string };

const URL_PATTERN = /https?:\/\/[^\s<>"]+/gi;
/** More likely the sentence's than the address's. */
const TRAILING = /[.,;:!?'")\]}]+$/;

/** Splits a message into plain text and web addresses. Only http and https ever become links. */
export function messageParts(body: string): TextPart[] {
  const parts: TextPart[] = [];
  let end = 0;
  for (const match of body.matchAll(URL_PATTERN)) {
    let text = match[0].replace(TRAILING, "");
    // A closing bracket belongs to the address when it was opened there, as on Wikipedia.
    if (match[0][text.length] === ")" && text.includes("(")) text += ")";
    if (!URL.canParse(text)) continue;
    if (match.index > end) parts.push({ text: body.slice(end, match.index) });
    parts.push({ text, href: new URL(text).href });
    end = match.index + text.length;
  }
  if (end < body.length) parts.push({ text: body.slice(end) });
  return parts;
}
