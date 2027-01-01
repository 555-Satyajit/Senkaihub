import type { Metadata } from "next";
import { SupportPage, legalSection, readLegalDocument } from "@/features/legal";

export const metadata: Metadata = { title: "Help and contact | SenkaiHub" };
export const dynamic = "force-static";

export default function HelpPage() {
  const privacy = readLegalDocument("privacy");
  return (
    <SupportPage
      draftNote={privacy.filter((block) => block.type === "quote")}
      countryContacts={legalSection(privacy, "country-contacts")}
    />
  );
}
