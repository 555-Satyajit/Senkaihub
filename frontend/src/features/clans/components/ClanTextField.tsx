"use client";

import { useId } from "react";
import { useFormContext, useWatch, type FieldPath } from "react-hook-form";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { FieldError } from "@/features/auth";
import type { ClanFormValues } from "../model/create-clan-form";

interface ClanTextFieldProps {
  name: FieldPath<ClanFormValues>;
  label: string;
  maxLength: number;
  hint?: string;
  placeholder?: string;
  required?: boolean;
  multiline?: boolean;
  /** For a code such as the tag, which shouldn't be corrected like prose. */
  isCode?: boolean;
}

/** A labelled text input of the clan form, with its counter, hint and error. */
export function ClanTextField({
  name,
  label,
  maxLength,
  hint,
  placeholder,
  required = false,
  multiline = false,
  isCode = false,
}: ClanTextFieldProps) {
  const id = useId();
  const { register, control, getFieldState, formState } = useFormContext<ClanFormValues>();
  const value = useWatch({ control, name });
  const message = getFieldState(name, formState).error?.message;

  const shared = {
    id,
    maxLength,
    placeholder,
    required,
    "aria-invalid": Boolean(message),
    "aria-describedby": [message && `${id}-error`, hint && `${id}-hint`].filter(Boolean).join(" ") || undefined,
    ...register(name),
  };

  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor={id}>
          {label}
          {required && <span aria-hidden="true">*</span>}
        </Label>
        <span aria-hidden="true" className="text-xs text-muted-foreground tabular-nums">
          {String(value ?? "").length}/{maxLength}
        </span>
      </div>
      {multiline ? (
        <Textarea
          rows={4}
          className="max-h-60 rounded-[10px] border-border/50 bg-secondary/40 text-sm hover:bg-secondary/60 focus-visible:bg-secondary/70"
          {...shared}
        />
      ) : (
        <Input
          autoComplete="off"
          {...(isCode && { autoCapitalize: "characters", autoCorrect: "off", spellCheck: false })}
          className="h-10 rounded-[10px] border-border/50 bg-secondary/40 text-sm hover:bg-secondary/60 focus-visible:bg-secondary/70"
          {...shared}
        />
      )}
      {hint && (
        <p id={`${id}-hint`} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      {message && <FieldError id={`${id}-error`} message={message} />}
    </div>
  );
}
