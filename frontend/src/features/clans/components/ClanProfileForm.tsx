"use client";

import type { ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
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

/** Grouped cards for editing an existing clan's identity, joining rules, and role titles. */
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
      className="flex w-full min-w-0 flex-col gap-5 pb-4"
    >
      <section className="flex flex-col gap-4 rounded-[14px] border border-border/60 bg-card p-4 sm:p-5">
        <h4 className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
          Identity
        </h4>
        <ClanIdentityFields images={images} withTag={false} />
      </section>

      <section className="flex flex-col gap-4 rounded-[14px] border border-border/60 bg-card p-4 sm:p-5">
        <h4 className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
          Joining and description
        </h4>
        <ClanJoiningFields />
      </section>

      <section className="flex flex-col gap-4 rounded-[14px] border border-border/60 bg-card p-4 sm:p-5">
        <h4 className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
          Role titles
        </h4>
        <ClanRoleFields />
      </section>

      {error && (
        <div role="alert">
          <FieldError id="clan-profile-error" message={error} />
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3">
        <Button
          type="submit"
          size="lg"
          disabled={isSaving || isUploading}
          style={isSaving || isUploading ? undefined : { background: "var(--gradient-btn)" }}
          className="h-10 rounded-[10px] border-0 px-5 font-semibold text-primary-foreground shadow-sm"
        >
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
