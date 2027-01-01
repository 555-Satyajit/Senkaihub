import type { ReactNode } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { AuthPageShell } from "@/features/auth";
import type { Block } from "../model/legal-markdown";
import { LegalText } from "./LegalText";

/** The card that the public pages have in common, in the shell of the sign-in page. */
export function PublicPage({ action, children }: { action?: ReactNode; children: ReactNode }) {
  return (
    <AuthPageShell headerAction={action}>
      <Card className="w-full max-w-3xl border border-border/80 p-5 shadow-2xl sm:p-8">
        <CardContent className="flex flex-col gap-4 p-0 text-sm leading-relaxed wrap-break-word text-muted-foreground">
          {children}
        </CardContent>
      </Card>
    </AuthPageShell>
  );
}

export function LegalPage({ blocks }: { blocks: Block[] }) {
  return (
    <PublicPage
      action={
        <Button
          variant="outline"
          size="sm"
          nativeButton={false}
          render={<Link href="/support" />}
          className="rounded-lg text-xs"
        >
          Help and contact
        </Button>
      }
    >
      <LegalText blocks={blocks} />
    </PublicPage>
  );
}
