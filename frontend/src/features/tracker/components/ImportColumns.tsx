"use client";

import { useId } from "react";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { ListOptions } from "../model/list-import";
import type { SeriesKind } from "../model/series";

interface Option {
  value: string;
  label: string;
}

interface PickProps {
  label: string;
  items: Option[];
  value: string | null;
  onPick: (value: string) => void;
  disabled: boolean;
}

function Pick({ label, items, value, onPick, disabled }: PickProps) {
  const id = useId();
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <Label id={id}>{label}</Label>
      <Select
        items={items}
        value={value}
        onValueChange={(next) => next !== null && onPick(next)}
        disabled={disabled}
      >
        <SelectTrigger aria-labelledby={id} className="w-full">
          <SelectValue placeholder="Pick a column" />
        </SelectTrigger>
        <SelectContent align="start">
          {items.map((item) => (
            <SelectItem key={item.value} value={item.value}>
              {item.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}

const NO_KIND = "none";
const KINDS: Option[] = [
  { value: "anime", label: "Anime" },
  { value: "manga", label: "Manga" },
];

interface ImportColumnsProps {
  names: string[];
  value: ListOptions;
  onValueChange: (value: ListOptions) => void;
  disabled: boolean;
}

/** Says what the columns of a spreadsheet mean. */
export function ImportColumns({ names, value, onValueChange, disabled }: ImportColumnsProps) {
  const columns = names.map((label, index) => ({ value: String(index), label }));
  const text = (column: number | null) => (column === null ? null : String(column));
  return (
    <fieldset className="grid gap-3 sm:grid-cols-2">
      <legend className="sr-only">What the columns mean</legend>
      <Pick
        label="Title"
        items={columns}
        value={text(value.title)}
        onPick={(next) => onValueChange({ ...value, title: Number(next) })}
        disabled={disabled}
      />
      <Pick
        label="Your progress"
        items={columns}
        value={text(value.unit)}
        onPick={(next) => onValueChange({ ...value, unit: Number(next) })}
        disabled={disabled}
      />
      <Pick
        label="Anime or manga"
        items={[{ value: NO_KIND, label: "No such column" }, ...columns]}
        value={text(value.kind) ?? NO_KIND}
        onPick={(next) => onValueChange({ ...value, kind: next === NO_KIND ? null : Number(next) })}
        disabled={disabled}
      />
      <Pick
        label="Rows that don’t say are"
        items={KINDS}
        value={value.defaultKind}
        onPick={(next) => onValueChange({ ...value, defaultKind: next as SeriesKind })}
        disabled={disabled}
      />
    </fieldset>
  );
}
