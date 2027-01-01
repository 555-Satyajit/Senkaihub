import type { Metadata } from "next";
import { LegalPage, readLegalDocument } from "@/features/legal";

export const metadata: Metadata = { title: "Privacy Policy | SenkaiHub" };
export const dynamic = "force-static";

export default function PrivacyPage() {
  return <LegalPage blocks={readLegalDocument("privacy")} />;
}
