import type { ReactNode } from "react";
import Link from "next/link";
import { Mail } from "lucide-react";
import { Button } from "@/components/ui/button";
import { SUPPORT_EMAIL, supportMailto } from "@/lib/support";
import type { Block } from "../model/legal-markdown";
import { PublicPage } from "./LegalPage";
import { LegalText } from "./LegalText";

const LINK_CLASSES = "text-foreground underline underline-offset-2 hover:text-primary";

interface Topic {
  title: string;
  text: ReactNode;
  button: string;
  subject: string;
}

const TOPICS: Topic[] = [
  {
    title: "Contact us",
    text: "Questions, feedback, or something about your account.",
    button: "Email us",
    subject: "Help",
  },
  {
    title: "Report a problem",
    text: "Tell us what you did, what happened, and which device and browser you use. To report a post or a person, use Report on the content instead.",
    button: "Report a problem",
    subject: "Problem report",
  },
  {
    title: "Appeal a decision",
    text: "If you think we got a decision about your content or your account wrong, a person will look at it again. Give your username and say what it is about.",
    button: "Appeal a decision",
    subject: "Appeal",
  },
  {
    title: "Copyright claims",
    text: (
      <>
        If your work was posted without your permission, write to us. You don&apos;t need an account.
        The{" "}
        <Link href="/terms#6-copyright-claims" className={LINK_CLASSES}>
          Terms of Service
        </Link>{" "}
        list what to include.
      </>
    ),
    button: "Send a copyright claim",
    subject: "Copyright claim",
  },
];

interface SupportPageProps {
  /** The note that the legal texts are drafts: the country contacts come from them. */
  draftNote: Block[];
  countryContacts: Block[];
}

/** Everything goes by email, so it also works for people without an account. */
export function SupportPage({ draftNote, countryContacts }: SupportPageProps) {
  return (
    <PublicPage>
      <LegalText blocks={draftNote} />
      <h1 className="font-heading text-2xl font-black tracking-tight text-foreground sm:text-3xl">
        Help and contact
      </h1>
      <p>
        Each button opens an email with the subject filled in. You can also write to{" "}
        <a href={`mailto:${SUPPORT_EMAIL}`} className={LINK_CLASSES}>
          {SUPPORT_EMAIL}
        </a>{" "}
        yourself.
      </p>
      {TOPICS.map(({ title, text, button, subject }) => (
        <section key={title} className="flex flex-col items-start gap-2 border-t border-border/40 pt-4">
          <h2 className="font-heading text-lg font-bold tracking-tight text-foreground">{title}</h2>
          <p>{text}</p>
          <Button
            variant="outline"
            nativeButton={false}
            render={<a href={supportMailto(subject)} />}
            className="mt-1"
          >
            <Mail aria-hidden="true" />
            {button}
          </Button>
        </section>
      ))}
      <section className="flex flex-col gap-2 border-t border-border/40 pt-4">
        <h2 className="font-heading text-lg font-bold tracking-tight text-foreground">
          Country contacts
        </h2>
        <LegalText blocks={countryContacts} />
      </section>
    </PublicPage>
  );
}
