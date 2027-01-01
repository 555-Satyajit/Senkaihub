import type { Metadata } from "next";
import { LegalPage, readLegalDocument } from "@/features/legal";

export const metadata: Metadata = { title: "Community Guidelines | SenkaiHub" };
export const dynamic = "force-static";

export default function GuidelinesPage() {
  return <LegalPage blocks={readLegalDocument("guidelines")} />;
}
