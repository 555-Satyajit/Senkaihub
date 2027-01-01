"use client";

import { useId } from "react";
import { Controller, useFormContext } from "react-hook-form";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { JoinPolicy } from "../model/clan";
import { JOIN_POLICIES, JOIN_POLICY_LABELS } from "../model/clan-labels";
import { DESCRIPTION_MAX, type ClanFormValues } from "../model/create-clan-form";
import { ClanTextField } from "./ClanTextField";

const WHAT_IT_MEANS: Record<JoinPolicy, string> = {
  open: "Anyone can join at once.",
  approval: "People apply, and you decide.",
  invite: "Nobody can join or apply on their own.",
};

export function ClanJoiningFields() {
  const id = useId();
  const { control } = useFormContext<ClanFormValues>();
  return (
    <>
      <div className="flex flex-col gap-2">
        <span id={`${id}-policy`} className="text-sm font-medium">
          Who can join
        </span>
        <Controller
          control={control}
          name="joinPolicy"
          render={({ field }) => (
            <RadioGroup
              aria-labelledby={`${id}-policy`}
              value={field.value}
              onValueChange={field.onChange}
              className="gap-0 divide-y divide-border/40"
            >
              {JOIN_POLICIES.map((policy, index) => (
                <Label
                  key={policy}
                  className="cursor-pointer items-start gap-3 py-3 font-normal first:pt-1 last:pb-1"
                >
                  <RadioGroupItem
                    value={policy}
                    ref={index === 0 ? field.ref : undefined}
                    className="mt-0.5"
                  />
                  <span className="flex flex-col gap-0.5">
                    <span className="text-sm font-medium text-foreground">
                      {JOIN_POLICY_LABELS[policy]}
                    </span>
                    <span className="text-xs text-muted-foreground">{WHAT_IT_MEANS[policy]}</span>
                  </span>
                </Label>
              ))}
            </RadioGroup>
          )}
        />
      </div>
      <ClanTextField
        name="description"
        label="Description"
        maxLength={DESCRIPTION_MAX}
        placeholder="What you do together, when you meet, and who you're looking for"
        multiline
      />
    </>
  );
}
