"use client";

import { useId, type ReactNode } from "react";
import { Controller, useFormContext } from "react-hook-form";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { CLAN_FOCUSES, FOCUS_LABELS } from "../model/clan-labels";
import { MOTTO_MAX, NAME_MAX, TAG_MAX, type ClanFormValues } from "../model/create-clan-form";
import { ClanTextField } from "./ClanTextField";

interface ClanIdentityFieldsProps {
  /** The crest and banner pickers. */
  images: ReactNode;
  /** A clan keeps its tag for good, so editing leaves it out. */
  withTag?: boolean;
}

export function ClanIdentityFields({ images, withTag = true }: ClanIdentityFieldsProps) {
  const id = useId();
  const { control } = useFormContext<ClanFormValues>();
  return (
    <>
      <ClanTextField name="name" label="Name" maxLength={NAME_MAX} required />
      {withTag && (
        <ClanTextField
          name="tag"
          label="Tag"
          maxLength={TAG_MAX}
          hint="2-5 letters or numbers. It can't be changed later."
          required
          isCode
        />
      )}
      <ClanTextField
        name="motto"
        label="Motto"
        maxLength={MOTTO_MAX}
        placeholder="One line people will see in the directory"
      />
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-focus`}>Focus</Label>
        <Controller
          control={control}
          name="focus"
          render={({ field }) => (
            <Select
              items={FOCUS_LABELS}
              value={field.value}
              onValueChange={field.onChange}
              inputRef={field.ref}
            >
              <SelectTrigger
                id={`${id}-focus`}
                className="w-full rounded-[10px] border-border/50 bg-secondary/40 text-sm hover:bg-secondary/60 data-[size=default]:h-10"
              >
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {CLAN_FOCUSES.map((focus) => (
                  <SelectItem key={focus} value={focus}>
                    {FOCUS_LABELS[focus]}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
        />
      </div>
      {images}
    </>
  );
}
