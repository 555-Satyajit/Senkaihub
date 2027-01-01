"use client";

import { useId, useState } from "react";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  dayOptions,
  MONTH_OPTIONS,
  withPart,
  yearOptions,
  type DateParts,
} from "../model/date-of-birth";
import { FieldError } from "./FieldError";

interface DateOfBirthFieldProps {
  value: DateParts;
  onChange: (value: DateParts) => void;
  /** Takes the focus when the date is missing or refused. */
  firstRef: React.Ref<HTMLButtonElement>;
  errorMessage?: string;
}

export function DateOfBirthField({ value, onChange, firstRef, errorMessage }: DateOfBirthFieldProps) {
  const id = useId();
  const [years] = useState(() => yearOptions(new Date().getFullYear()));
  const selects = [
    { part: "month", label: "Month", autoComplete: "bday-month", options: MONTH_OPTIONS },
    { part: "day", label: "Day", autoComplete: "bday-day", options: dayOptions(value) },
    { part: "year", label: "Year", autoComplete: "bday-year", options: years },
  ] as const;

  return (
    <fieldset className="flex min-w-0 flex-col gap-1.5">
      <legend className="mb-1.5 text-xs font-semibold text-foreground uppercase tracking-wider">
        Date of birth
      </legend>
      <p id={`${id}-hint`} className="text-xs text-muted-foreground">
        Private: other members never see it. You can&apos;t change it later.
      </p>
      <div className="grid grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_minmax(0,1.2fr)] gap-2.5">
        {selects.map(({ part, label, autoComplete, options }, index) => (
          <Select
            key={part}
            items={options}
            value={value[part] || null}
            onValueChange={(picked) => onChange(withPart(value, { [part]: picked ?? "" }))}
            autoComplete={autoComplete}
          >
            <SelectTrigger
              ref={index === 0 ? firstRef : undefined}
              aria-label={label}
              aria-invalid={errorMessage ? true : undefined}
              aria-describedby={errorMessage ? `${id}-hint ${id}-error` : `${id}-hint`}
              className="w-full cursor-pointer rounded-xl border-border/80 bg-muted/50 pl-3.5 text-base font-medium data-[size=default]:h-12"
            >
              <SelectValue placeholder={label} />
            </SelectTrigger>
            <SelectContent align="start" alignItemWithTrigger={false}>
              {options.map((option) => (
                <SelectItem key={option.value} value={option.value}>
                  {option.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        ))}
      </div>
      {errorMessage && <FieldError id={`${id}-error`} message={errorMessage} />}
    </fieldset>
  );
}
