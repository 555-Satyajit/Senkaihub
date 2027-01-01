"use client";

import { Minus, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { stepUnit } from "../model/series";

interface UnitFieldProps {
  id: string;
  /** "episode" or "chapter", for the names of the buttons. */
  unit: string;
  value: string;
  onValueChange: (value: string) => void;
  min: number;
  max: number;
  required?: boolean;
  disabled?: boolean;
  isInvalid?: boolean;
  describedBy?: string;
}

/** An episode or chapter: a number field between − and +. Its label belongs to the caller. */
export function UnitField({
  id,
  unit,
  value,
  onValueChange,
  min,
  max,
  required,
  disabled,
  isInvalid,
  describedBy,
}: UnitFieldProps) {
  const step = (by: 1 | -1) => onValueChange(stepUnit(value, by, min, max));
  return (
    <div className="flex items-center gap-1.5">
      <Button
        type="button"
        variant="outline"
        size="icon-lg"
        aria-label={`One ${unit} less`}
        disabled={disabled}
        onClick={() => step(-1)}
      >
        <Minus aria-hidden="true" />
      </Button>
      <Input
        id={id}
        type="number"
        inputMode="numeric"
        min={min}
        max={max}
        step={1}
        required={required}
        disabled={disabled}
        aria-invalid={isInvalid || undefined}
        aria-describedby={describedBy}
        value={value}
        onChange={(event) => onValueChange(event.target.value)}
        className="h-10 w-20 [appearance:textfield] text-center tabular-nums [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
      />
      <Button
        type="button"
        variant="outline"
        size="icon-lg"
        aria-label={`One ${unit} more`}
        disabled={disabled}
        onClick={() => step(1)}
      >
        <Plus aria-hidden="true" />
      </Button>
    </div>
  );
}
