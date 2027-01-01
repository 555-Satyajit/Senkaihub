/** The Markdown that the texts in docs/legal use, and no more. */

export type Inline =
  | { type: "text"; text: string }
  | { type: "strong"; content: Inline[] }
  | { type: "link"; href: string; text: string };

export type Block =
  | { type: "heading"; level: number; id: string; text: string }
  | { type: "paragraph" | "quote"; content: Inline[] }
  | { type: "list"; isOrdered: boolean; items: Inline[][] }
  | { type: "table"; header: Inline[][]; rows: Inline[][][] };

const HEADING = /^(#{1,6}) (.+)$/;
const ITEM = /^(?:[-*]|(\d+)\.) (.+)$/;
const INLINE = /\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)]+)\)|([\w.+-]+@[\w-]+(?:\.[\w-]+)+)/g;

/** Bold text, links and email addresses. A [placeholder] without an address stays as it is. */
export function parseInline(source: string): Inline[] {
  const found: Inline[] = [];
  let end = 0;
  for (const match of source.matchAll(INLINE)) {
    const [whole, strong, label, href, email] = match;
    if (match.index > end) found.push({ type: "text", text: source.slice(end, match.index) });
    if (strong) found.push({ type: "strong", content: parseInline(strong) });
    else if (email) found.push({ type: "link", href: `mailto:${email}`, text: email });
    else found.push({ type: "link", href, text: label });
    end = match.index + whole.length;
  }
  if (end < source.length) found.push({ type: "text", text: source.slice(end) });
  return found;
}

/** What a link to the heading ends with: "6. Copyright claims" is #6-copyright-claims. */
const headingId = (text: string) =>
  text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");

const tableCells = (line: string) =>
  line
    .replace(/^\||\|$/g, "")
    .split("|")
    .map((cell) => parseInline(cell.trim()));

export function parseLegalMarkdown(source: string): Block[] {
  const blocks: Block[] = [];
  // Lines that follow each other without an empty one belong to the same text, list or table.
  let isContinued = false;
  for (const line of source.split("\n").map((raw) => raw.trim())) {
    const last = isContinued ? blocks.at(-1) : undefined;
    isContinued = line !== "";
    if (!line) continue;

    const heading = HEADING.exec(line);
    const item = ITEM.exec(line);
    if (heading) {
      const text = heading[2];
      blocks.push({ type: "heading", level: heading[1].length, id: headingId(text), text });
      isContinued = false;
    } else if (item) {
      const isOrdered = item[1] !== undefined;
      const content = parseInline(item[2]);
      if (last?.type === "list" && last.isOrdered === isOrdered) last.items.push(content);
      else blocks.push({ type: "list", isOrdered, items: [content] });
    } else if (line.startsWith("|")) {
      if (last?.type !== "table") blocks.push({ type: "table", header: tableCells(line), rows: [] });
      else if (!/^[|\s:-]+$/.test(line)) last.rows.push(tableCells(line));
    } else {
      const type = line.startsWith(">") ? "quote" : "paragraph";
      const content = parseInline(line.replace(/^>\s*/, ""));
      if (last?.type === type) last.content.push({ type: "text", text: " " }, ...content);
      else blocks.push({ type, content });
    }
  }
  return blocks;
}

/** What is below this heading, up to the next one of its level or above. */
export function legalSection(blocks: Block[], id: string): Block[] {
  const start = blocks.findIndex((block) => block.type === "heading" && block.id === id);
  const heading = blocks[start];
  if (heading?.type !== "heading") throw new Error(`There is no heading #${id}`);
  const rest = blocks.slice(start + 1);
  const end = rest.findIndex((block) => block.type === "heading" && block.level <= heading.level);
  return end < 0 ? rest : rest.slice(0, end);
}
