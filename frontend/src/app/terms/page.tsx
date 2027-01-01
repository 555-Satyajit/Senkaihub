import type { Metadata } from "next";
import { LegalPage, readLegalDocument } from "@/features/legal";

export const metadata: Metadata = { title: "Terms of Service | SenkaiHub" };
export const dynamic = "force-static";

export default function TermsPage() {
  return <LegalPage blocks={readLegalDocument("terms")} />;
}
