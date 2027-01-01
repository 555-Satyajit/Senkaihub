"use client";

import { useId, type ReactNode } from "react";
import { Loader2 } from "lucide-react";
import { Controller, useFormContext } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { DialogFooter } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Separator } from "@/components/ui/separator";
import { FieldError } from "@/features/auth";
import {
  CLAN_FOCUSES,
  CLAN_ROLES,
  FOCUS_LABELS,
  JOIN_POLICIES,
  JOIN_POLICY_LABELS,
  ROLE_LABELS,
} from "../model/clan-labels";
import {
  DESCRIPTION_MAX,
  MOTTO_MAX,
  NAME_MAX,
  TAG_MAX,
  TITLE_MAX,
  type ClanFormValues,
} from "../model/create-clan-form";
import { ClanTextField } from "./ClanTextField";

interface CreateClanFormProps {
  images: ReactNode;
  /** A problem with the whole request, not with one input. */
  error?: string;
  isUploading: boolean;
  isCreating: boolean;
  onCancel?: () => void;
  onSubmit: () => void;
}

export function CreateClanForm({
  images,
  error,
  isUploading,
  isCreating,
  onCancel,
  onSubmit,
}: CreateClanFormProps) {
  const id = useId();
  const { control } = useFormContext<ClanFormValues>();

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      className="flex min-w-0 flex-col gap-4"
    >
      {error && (
        <div role="alert">
          <FieldError id="create-clan-error" message={error} />
        </div>
      )}

      {images}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-[minmax(0,1fr)_172px]">
        <ClanTextField name="name" label="Name" maxLength={NAME_MAX} required />
        <ClanTextField
          name="tag"
          label="Tag"
          maxLength={TAG_MAX}
          hint="2-5 chars, permanent"
          required
          isCode
        />
      </div>

      <ClanTextField
        name="motto"
        label="Motto"
        maxLength={MOTTO_MAX}
        placeholder="One line people will see in the directory"
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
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
                <SelectTrigger id={`${id}-focus`} className="w-full data-[size=default]:h-10">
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

        <div className="flex flex-col gap-1.5">
          <Label htmlFor={`${id}-policy`}>Who can join</Label>
          <Controller
            control={control}
            name="joinPolicy"
            render={({ field }) => (
              <Select
                items={JOIN_POLICY_LABELS}
                value={field.value}
                onValueChange={field.onChange}
                inputRef={field.ref}
              >
                <SelectTrigger id={`${id}-policy`} className="w-full data-[size=default]:h-10">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {JOIN_POLICIES.map((policy) => (
                    <SelectItem key={policy} value={policy}>
                      {JOIN_POLICY_LABELS[policy]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          />
        </div>
      </div>

      <ClanTextField
        name="description"
        label="Description"
        maxLength={DESCRIPTION_MAX}
        placeholder="What you do together, when you meet, and who you're looking for"
        multiline
      />

      <Separator />

      <section aria-labelledby={`${id}-roles-heading`} className="flex flex-col gap-3">
        <div>
          <h3 id={`${id}-roles-heading`} className="text-sm font-semibold text-foreground">
            Role titles
          </h3>
          <p className="text-xs text-muted-foreground">
            Give the four fixed roles your own names, or leave any blank to keep the defaults.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {CLAN_ROLES.map((role) => (
            <ClanTextField
              key={role}
              name={`roleTitles.${role}`}
              label={`${ROLE_LABELS[role]} title`}
              maxLength={TITLE_MAX}
              placeholder={ROLE_LABELS[role]}
            />
          ))}
        </div>
      </section>

      <DialogFooter>
        {isUploading && (
          <p role="status" className="self-center text-xs text-muted-foreground sm:mr-auto">
            Waiting for your image…
          </p>
        )}
        {onCancel && (
          <Button type="button" variant="outline" disabled={isCreating} onClick={onCancel}>
            Cancel
          </Button>
        )}
        <Button type="submit" disabled={isCreating || isUploading}>
          {isCreating && <Loader2 aria-hidden="true" className="animate-spin" />}
          {isCreating ? "Creating…" : "Create clan"}
        </Button>
      </DialogFooter>
    </form>
  );
}
