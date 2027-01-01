"use client";

import { useId } from "react";
import { Info } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { FieldError } from "@/features/auth";
import { PROVENANCE_OPTIONS, type Provenance } from "../model/provenance";

interface ProvenancePickerProps {
  value: Provenance;
  onValueChange: (value: Provenance) => void;
  sourceUrl: string;
  onSourceUrlChange: (value: string) => void;
  onSourceUrlBlur: () => void;
  sourceUrlError: string | null;
  sourceUrlRef: React.Ref<HTMLInputElement>;
  /** The file carries an AI generator's tags. */
  aiMetadataDetected: boolean;
  disabled: boolean;
}

/** "How was this made?", with the link to the original when it's a repost. */
export function ProvenancePicker({
  value,
  onValueChange,
  sourceUrl,
  onSourceUrlChange,
  onSourceUrlBlur,
  sourceUrlError,
  sourceUrlRef,
  aiMetadataDetected,
  disabled,
}: ProvenancePickerProps) {
  const id = useId();

  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex flex-col gap-0.5">
        <span
          id={`${id}-label`}
          className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase"
        >
          How was this made?
        </span>
        {/* Always in the page, so the note is announced when the check finds something. */}
        <p role="status" className="flex items-start gap-1.5 text-xs text-accent">
          {aiMetadataDetected && (
            <>
              <Info aria-hidden="true" className="mt-px size-3.5 shrink-0" />
              We found AI generation data in this file.
            </>
          )}
        </p>
      </div>

      <RadioGroup
        aria-labelledby={`${id}-label`}
        value={value}
        onValueChange={(next) => onValueChange(next as Provenance)}
        disabled={disabled}
        className="grid grid-cols-2 gap-1.5"
      >
        {PROVENANCE_OPTIONS.map((option) => (
          <Label
            key={option.value}
            className="min-h-10 cursor-pointer items-start gap-2 rounded-[10px] border border-border/50 bg-secondary/25 px-2.5 py-2 font-normal transition-colors has-data-checked:border-primary/70 has-data-checked:bg-primary/10"
          >
            <RadioGroupItem value={option.value} className="mt-0.5 shrink-0 border-muted-foreground" />
            <span className="flex min-w-0 flex-col gap-0.5">
              <span className="text-xs leading-tight font-semibold text-foreground">{option.label}</span>
              <span className="text-[11px] leading-snug text-muted-foreground">{option.help}</span>
            </span>
          </Label>
        ))}
      </RadioGroup>

      {value === "repost" && (
        <div className="flex flex-col gap-1.5 pt-1">
          <Label htmlFor={`${id}-source`} className="text-xs">
            Link to the original (required)
          </Label>
          <Input
            ref={sourceUrlRef}
            id={`${id}-source`}
            name="source_url"
            type="url"
            inputMode="url"
            autoComplete="off"
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            aria-required="true"
            placeholder="https://"
            value={sourceUrl}
            onChange={(event) => onSourceUrlChange(event.target.value)}
            onBlur={onSourceUrlBlur}
            disabled={disabled}
            aria-invalid={Boolean(sourceUrlError)}
            aria-describedby={sourceUrlError ? `${id}-source-error` : undefined}
            className="h-9 rounded-[8px] border-border/50 bg-secondary/40 text-xs"
          />
          {sourceUrlError && <FieldError id={`${id}-source-error`} message={sourceUrlError} />}
        </div>
      )}
    </div>
  );
}
