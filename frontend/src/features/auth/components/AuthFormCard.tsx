import type { ReactNode } from "react";
import { ArrowRight, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { AuthBrand } from "./AuthPageShell";

interface AuthFormCardProps {
  headingId: string;
  title: string;
  description: string;
  /** An error that belongs to no field. */
  errorMessage?: string;
  children: ReactNode;
}

/** The card around the sign-up forms. */
export function AuthFormCard({
  headingId,
  title,
  description,
  errorMessage,
  children,
}: AuthFormCardProps) {
  return (
    <Card className="w-full max-w-lg border border-border/80 p-6 sm:p-8 shadow-2xl">
      <CardContent className="p-0 flex flex-col gap-6">
        <div className="flex flex-col items-center text-center gap-2">
          <AuthBrand size="lg" />
          <h1 id={headingId} className="text-2xl font-bold tracking-tight text-foreground mt-1">
            {title}
          </h1>
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>

        {errorMessage && (
          <p
            role="alert"
            className="p-3 text-sm rounded-lg bg-destructive/15 border border-destructive/30 text-foreground"
          >
            {errorMessage}
          </p>
        )}

        {children}
      </CardContent>
    </Card>
  );
}

interface AuthSubmitButtonProps {
  label: string;
  savingLabel: string;
  isSaving: boolean;
}

export function AuthSubmitButton({ label, savingLabel, isSaving }: AuthSubmitButtonProps) {
  return (
    <Button
      type="submit"
      disabled={isSaving}
      className="w-full h-12 rounded-lg bg-(image:--gradient-btn) text-primary-foreground font-semibold text-sm shadow-md hover:brightness-110"
    >
      {isSaving ? (
        <>
          <Loader2 aria-hidden="true" className="size-4 animate-spin" />
          {savingLabel}
        </>
      ) : (
        <>
          {label} <ArrowRight aria-hidden="true" className="size-4" />
        </>
      )}
    </Button>
  );
}
