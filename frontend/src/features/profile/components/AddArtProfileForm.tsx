"use client";

import { useId } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FieldError } from "@/features/auth";
import { addArtistLinkSchema, type AddArtistLinkValues } from "../model/artist-links";

interface AddArtProfileFormProps {
  /** Resolves to null on success, or to the error text to show. */
  onAdd: (profileUrl: string) => Promise<string | null>;
}

export function AddArtProfileForm({ onAdd }: AddArtProfileFormProps) {
  const id = useId();
  const {
    register,
    handleSubmit,
    reset,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<AddArtistLinkValues>({
    resolver: zodResolver(addArtistLinkSchema),
    defaultValues: { profileUrl: "" },
  });
  const error = errors.profileUrl?.message;

  const submit = handleSubmit(async ({ profileUrl }) => {
    const failure = await onAdd(profileUrl);
    if (failure) setError("profileUrl", { message: failure }, { shouldFocus: true });
    else reset();
  });

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-1.5">
      <Label htmlFor={id} className="text-xs font-bold text-foreground">
        Profile link
      </Label>
      <div className="flex items-center gap-2">
        <Input
          id={id}
          type="url"
          autoComplete="off"
          readOnly={isSubmitting} // a successful add clears the field
          placeholder="https://x.com/yourname"
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : `${id}-hint`}
          className="h-9 bg-secondary/40 border-border/70 text-foreground"
          {...register("profileUrl")}
        />
        <Button type="submit" className="h-9 px-4" disabled={isSubmitting}>
          {isSubmitting && <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />}
          {isSubmitting ? "Adding…" : "Add"}
        </Button>
      </div>
      {error ? (
        <FieldError id={`${id}-error`} message={error} />
      ) : (
        <p id={`${id}-hint`} className="text-xs text-muted-foreground">
          Pixiv, X, Bluesky, or another site where you post art.
        </p>
      )}
    </form>
  );
}
