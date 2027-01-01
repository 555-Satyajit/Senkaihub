import { Fragment } from "react";
import Link from "next/link";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { Block, Inline } from "../model/legal-markdown";

const LINK_CLASSES = "text-foreground underline underline-offset-2 hover:text-primary";

function InlineText({ content }: { content: Inline[] }) {
  return content.map((part, index) => {
    switch (part.type) {
      case "text":
        return <Fragment key={index}>{part.text}</Fragment>;
      case "strong":
        return (
          <strong key={index} className="font-semibold text-foreground">
            <InlineText content={part.content} />
          </strong>
        );
      case "link":
        return part.href.startsWith("/") ? (
          <Link key={index} href={part.href} className={LINK_CLASSES}>
            {part.text}
          </Link>
        ) : (
          <a key={index} href={part.href} className={LINK_CLASSES}>
            {part.text}
          </a>
        );
    }
  });
}

function Heading({ level, id, text }: { level: number; id: string; text: string }) {
  if (level === 1) {
    return (
      <h1 className="font-heading text-2xl font-black tracking-tight text-balance text-foreground sm:text-3xl">
        {text}
      </h1>
    );
  }
  const Tag = level === 2 ? "h2" : "h3";
  return (
    <Tag id={id} className="scroll-mt-6 pt-3 font-heading text-lg font-bold tracking-tight text-foreground">
      {text}
    </Tag>
  );
}

function LegalBlock({ block }: { block: Block }) {
  switch (block.type) {
    case "heading":
      return <Heading {...block} />;
    case "paragraph":
      return (
        <p>
          <InlineText content={block.content} />
        </p>
      );
    case "quote":
      return (
        <p
          role="note"
          className="rounded-lg border border-accent/40 bg-accent/10 p-3 text-foreground"
        >
          <InlineText content={block.content} />
        </p>
      );
    case "list": {
      const Tag = block.isOrdered ? "ol" : "ul";
      return (
        <Tag className={`space-y-1.5 pl-5 ${block.isOrdered ? "list-decimal" : "list-disc"}`}>
          {block.items.map((item, index) => (
            <li key={index}>
              <InlineText content={item} />
            </li>
          ))}
        </Tag>
      );
    }
    case "table":
      return (
        <Table>
          <TableHeader>
            <TableRow>
              {block.header.map((cell, index) => (
                <TableHead key={index} scope="col" className="align-bottom whitespace-normal">
                  <InlineText content={cell} />
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {block.rows.map((row, rowIndex) => (
              <TableRow key={rowIndex}>
                {row.map((cell, index) => (
                  <TableCell key={index} className="align-top whitespace-normal">
                    <InlineText content={cell} />
                  </TableCell>
                ))}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      );
  }
}

/** A text from docs/legal, or a part of one. */
export function LegalText({ blocks }: { blocks: Block[] }) {
  return blocks.map((block, index) => <LegalBlock key={index} block={block} />);
}
