// @vitest-environment happy-dom
import { readFileSync } from "node:fs";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import HelpPage from "@/app/support/page";
import { LegalPage } from "./components/LegalPage";
import { readLegalDocument } from "./model/legal-documents";
import { parseInline } from "./model/legal-markdown";

afterEach(cleanup);

const squash = (text: string | null) => (text ?? "").replace(/\s+/g, " ").trim();

describe.each([
  ["terms", "TERMS_OF_SERVICE.md", "Terms of Service"],
  ["privacy", "PRIVACY_POLICY.md", "Privacy Policy"],
  ["guidelines", "COMMUNITY_GUIDELINES.md", "Community Guidelines"],
] as const)("the %s page", (name, file, title) => {
  it("says everything the file says, without leftover Markdown", () => {
    render(<LegalPage blocks={readLegalDocument(name)} />);
    const main = screen.getByRole("main");
    const shown = squash(main.textContent);
    for (const line of readFileSync(`../docs/legal/${file}`, "utf8").split("\n")) {
      const isRule = /^[|\s:-]*$/.test(line);
      const cells = line.startsWith("|") ? line.split("|") : [line.replace(/^(#+|>|[-*]|\d+\.) /, "")];
      for (const cell of isRule ? [] : cells) {
        const plain = cell.replaceAll("**", "").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
        expect(shown).toContain(squash(plain));
      }
    }
    expect(shown).not.toMatch(/\*\*|\]\(|##/);
  });

  it("has one main heading, sections below it, and the draft note", () => {
    render(<LegalPage blocks={readLegalDocument(name)} />);
    expect(screen.getAllByRole("heading", { level: 1 }).map((h) => h.textContent)).toEqual([title]);
    expect(screen.getAllByRole("heading", { level: 2 }).length).toBeGreaterThan(3);
    expect(screen.getByRole("note").textContent).toMatch(/^Draft/);
  });
});

it("links pages and email addresses, and leaves placeholders alone", () => {
  expect(parseInline("See [Terms](/terms) or a@b.com [placeholder address].")).toEqual([
    { type: "text", text: "See " },
    { type: "link", href: "/terms", text: "Terms" },
    { type: "text", text: " or " },
    { type: "link", href: "mailto:a@b.com", text: "a@b.com" },
    { type: "text", text: " [placeholder address]." },
  ]);
});

it("offers every kind of help by email, with the subject filled in", () => {
  render(<HelpPage />);
  const main = within(screen.getByRole("main"));
  for (const [name, subject] of [
    ["Email us", "Help"],
    ["Report a problem", "Problem%20report"],
    ["Appeal a decision", "Appeal"],
    ["Send a copyright claim", "Copyright%20claim"],
  ]) {
    const button = main.getAllByText(name).find((element) => element.closest("a"));
    expect(button?.closest("a")?.getAttribute("href")).toBe(
      `mailto:support@senkaihub.com?subject=${subject}`,
    );
  }
  expect(main.getByText(/Grievance Officer/)).toBeTruthy();
  expect(main.getByRole("note").textContent).toMatch(/^Draft/);
  // The link into the Terms leads to a heading that is really there.
  const ids = readLegalDocument("terms").map((block) => (block.type === "heading" ? block.id : ""));
  expect(ids).toContain("6-copyright-claims");
});
