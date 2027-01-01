import { readFileSync } from "node:fs";
import path from "node:path";
import { parseLegalMarkdown, type Block } from "./legal-markdown";

const FILES = {
  terms: "TERMS_OF_SERVICE.md",
  privacy: "PRIVACY_POLICY.md",
  guidelines: "COMMUNITY_GUIDELINES.md",
} as const;

export type LegalDocument = keyof typeof FILES;

/**
 * The text that the team and its lawyer edit, so that a page can't say anything else. Read while
 * the site is built: the pages are static, and nothing needs the files afterwards.
 */
export function readLegalDocument(name: LegalDocument): Block[] {
  const file = path.join(process.cwd(), "..", "docs", "legal", FILES[name]);
  return parseLegalMarkdown(readFileSync(file, "utf8"));
}
