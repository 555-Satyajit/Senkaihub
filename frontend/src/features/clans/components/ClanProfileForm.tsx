"use client";

import type { ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { FieldError } from "@/features/auth";
import { ClanIdentityFields } from "./ClanIdentityFields";
import { ClanJoiningFields } from "./ClanJoiningFields";
import { ClanRoleFields } from "./ClanRoleFields";

interface ClanProfileFormProps {
  images: ReactNode;
  /** A problem with the whole request, not with one input. */
  error?: string;
  isUploading: boolean;
  isSaving: boolean;
  onSubmit: () => void;
}

/** The create dialog's fields on one page, for a clan that exists. */
export function ClanProfileForm({
  images,
  error,
  isUploading,
  isSaving,
  onSubmit,
}: ClanProfileFormProps) {
  return (
    <form
      noValidate
      aria-label="Clan profile"
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      className="flex max-w-2xl min-w-0 flex-col gap-5"
    >
      <ClanIdentityFields images={images} withTag={false} />
      <Separator />
      <ClanJoiningFields />
      <Separator />
      <ClanRoleFields />
      {error && (
        <div role="alert">
          <FieldError id="clan-profile-error" message={error} />
        </div>
      )}
      <div className="flex items-center gap-3">
        <Button type="submit" size="lg" disabled={isSaving || isUploading}>
          {isSaving && <Loader2 aria-hidden="true" className="animate-spin" />}
          {isSaving ? "Saving…" : "Save changes"}
        </Button>
        {isUploading && (
          <p role="status" className="text-xs text-muted-foreground">
            Waiting for your image…
          </p>
        )}
      </div>
    </form>
  );
}
