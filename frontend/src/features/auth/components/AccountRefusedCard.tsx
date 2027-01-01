import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { SUPPORT_EMAIL, supportMailto } from "@/lib/support";
import { LOGIN_PATH } from "../model/auth-redirect";
import type { AccountRefusal } from "../model/onboarding-errors";

/** Says why somebody can't come in. By now the account is erased or locked. */
export function AccountRefusedCard({ refusal }: { refusal: AccountRefusal }) {
  return (
    <Card className="w-full max-w-md border border-border/80 p-6 sm:p-8 shadow-2xl">
      <CardContent role="alert" className="p-0 flex flex-col items-center gap-4 text-center">
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          You can&apos;t use SenkaiHub yet
        </h1>
        <p className="text-sm text-muted-foreground">{refusal.message}</p>
        {refusal.isLocked && (
          <p className="text-sm text-muted-foreground">
            Is the date wrong? Write to{" "}
            <a
              href={supportMailto("Date of birth")}
              className="text-foreground underline underline-offset-2 hover:text-primary"
            >
              {SUPPORT_EMAIL}
            </a>
            .
          </p>
        )}
        <Button variant="outline" nativeButton={false} render={<Link href={LOGIN_PATH} />}>
          Back to Sign In
        </Button>
      </CardContent>
    </Card>
  );
}
