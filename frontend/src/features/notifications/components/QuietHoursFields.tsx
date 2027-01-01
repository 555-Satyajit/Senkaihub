import { useEffect, useId, useRef, useState } from "react";
import { Input } from "@/components/ui/input";

/** How long after the last change it is saved, for somebody who never leaves the field. */
const SAVE_AFTER_MS = 1000;

interface QuietHoursFieldsProps {
  /** "HH:MM" */
  start: string;
  end: string;
  onChange: (times: { start: string; end: string }) => void;
}

/**
 * From and to. A time field changes with every digit, so what is typed stays here until the field
 * is left or nothing changed for a moment. Give it a new `key` to drop what was typed.
 */
export function QuietHoursFields({ start, end, onChange }: QuietHoursFieldsProps) {
  const id = useId();
  const [typed, setTyped] = useState<{ start?: string; end?: string }>({});
  const [isSame, setIsSame] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const shown = { start: typed.start ?? start, end: typed.end ?? end };

  useEffect(() => () => clearTimeout(timer.current), []);

  const save = (times: typeof shown) => {
    clearTimeout(timer.current);
    const isComplete = times.start !== "" && times.end !== "" && times.start !== times.end;
    if (isComplete && (times.start !== start || times.end !== end)) onChange(times);
  };

  const field = (name: "start" | "end", label: string) => (
    <>
      <label htmlFor={`${id}-${name}`} className="text-xs text-muted-foreground">
        {label}
      </label>
      <Input
        id={`${id}-${name}`}
        type="time"
        required
        value={shown[name]}
        aria-invalid={isSame || undefined}
        aria-describedby={isSame ? `${id}-error` : undefined}
        onChange={(event) => {
          const times = { ...shown, [name]: event.target.value };
          setTyped(times);
          setIsSame(false);
          clearTimeout(timer.current);
          timer.current = setTimeout(() => save(times), SAVE_AFTER_MS);
        }}
        onBlur={() => {
          save(shown);
          const isNowSame = shown.start !== "" && shown.start === shown.end;
          setIsSame(isNowSame);
          // Equal times stay, to be corrected. An empty field goes back to the saved time.
          if (!isNowSame) setTyped({});
        }}
        // Without Chrome's clock, which would cover AM and PM. Phones open their picker anyway.
        className="w-28 rounded-full px-3.5 [&::-webkit-calendar-picker-indicator]:hidden"
      />
    </>
  );

  return (
    <div className="px-3.5 py-3">
      <div role="group" aria-label="Quiet hours" className="flex items-center gap-3">
        {field("start", "From")}
        {field("end", "to")}
      </div>
      {isSame && (
        <p id={`${id}-error`} role="alert" className="pt-2 text-xs text-destructive">
          Pick two different times.
        </p>
      )}
    </div>
  );
}
