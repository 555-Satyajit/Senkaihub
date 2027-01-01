"use client";

import type { ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DialogFooter } from "@/components/ui/dialog";
import { FieldError } from "@/features/auth";
import { CREATE_STEPS } from "../model/create-clan-form";
import { ClanIdentityFields } from "./ClanIdentityFields";
import { ClanJoiningFields } from "./ClanJoiningFields";
import { ClanRoleFields } from "./ClanRoleFields";

interface CreateClanFormProps {
  step: number;
  images: ReactNode;
  /** A problem with the whole request, not with one input. */
  error?: string;
  isUploading: boolean;
  isCreating: boolean;
  onBack: () => void;
  /** Goes to the next step or, on the last one, creates the clan. */
  onSubmit: () => void;
}

export function CreateClanForm({
  step,
  images,
  error,
  isUploading,
  isCreating,
  onBack,
  onSubmit,
}: CreateClanFormProps) {
  const isLast = step === CREATE_STEPS.length - 1;
  const { id, title } = CREATE_STEPS[step];
  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      className="flex min-w-0 flex-col gap-5"
    >
      <p role="status" className="text-sm font-medium text-muted-foreground">
        Step {step + 1} of {CREATE_STEPS.length}: <span className="text-foreground">{title}</span>
      </p>

      {error && (
        <div role="alert">
          <FieldError id="create-clan-error" message={error} />
        </div>
      )}

      {id === "identity" && <ClanIdentityFields images={images} />}
      {id === "roles" && <ClanRoleFields />}
      {id === "joining" && <ClanJoiningFields />}

      <DialogFooter>
        {isLast && isUploading && (
          <p role="status" className="self-center text-xs text-muted-foreground sm:mr-auto">
            Waiting for your image…
          </p>
        )}
        {step > 0 && (
          <Button type="button" variant="outline" disabled={isCreating} onClick={onBack}>
            Back
          </Button>
        )}
        <Button type="submit" disabled={isCreating || (isLast && isUploading)}>
          {isCreating && <Loader2 aria-hidden="true" className="animate-spin" />}
          {isCreating ? "Creating…" : isLast ? "Create clan" : "Continue"}
        </Button>
      </DialogFooter>
    </form>
  );
}
