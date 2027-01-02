"use client";

import { useId } from "react";
import { Controller, useFormContext } from "react-hook-form";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { FieldError } from "@/features/auth";
import type { ClanFocusList } from "../hooks/use-clan-focuses";
import type { ClanFocus } from "../model/clan";
import { defaultFocus, focusChoices } from "../model/clan-focus";
import type { ClanFormValues } from "../model/create-clan-form";
import { ClanFocusProblem } from "./ClanFocusProblem";

interface ClanFocusFieldProps {
  list: ClanFocusList;
  /** The tag of the clan being edited. */
  current?: ClanFocus;
  className?: string;
}

/** The focus select of the clan forms. */
export function ClanFocusField({ list, current, className = "" }: ClanFocusFieldProps) {
  const id = useId();
  const { control } = useFormContext<ClanFormValues>();
  const choices = focusChoices(list.focuses, current ?? null);
  return (
    <div className="flex flex-col gap-1.5">
      <Label htmlFor={id}>Focus</Label>
      <Controller
        control={control}
        name="focus"
        render={({ field, fieldState }) => (
          <>
            <Select
              items={choices.map(({ slug, name }) => ({ value: slug, label: name }))}
              value={field.value || (defaultFocus(list.focuses)?.slug ?? null)}
              onValueChange={field.onChange}
              inputRef={field.ref}
              disabled={choices.length === 0}
            >
              <SelectTrigger
                id={id}
                aria-invalid={Boolean(fieldState.error)}
                aria-describedby={fieldState.error ? `${id}-error` : undefined}
                className={`w-full data-[size=default]:h-10 ${className}`}
              >
                <SelectValue placeholder={list.isLoading ? "Loading…" : "Not loaded"} />
              </SelectTrigger>
              <SelectContent>
                {choices.map(({ slug, name }) => (
                  <SelectItem key={slug} value={slug}>
                    {name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {fieldState.error?.message && (
              <FieldError id={`${id}-error`} message={fieldState.error.message} />
            )}
          </>
        )}
      />
      {list.isError && <ClanFocusProblem onRetry={list.retry} />}
    </div>
  );
}
