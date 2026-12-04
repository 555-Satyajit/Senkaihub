import { AlertCircle } from "lucide-react";

/** Inline field error. The icon carries the "Error" text alternative so color is never the only cue. */
export function FieldError({ id, message }: { id: string; message: string }) {
  return (
    <p id={id} className="flex items-start gap-1.5 text-xs text-destructive">
      <AlertCircle role="img" aria-label="Error" className="size-3.5 shrink-0 mt-px" />
      <span>{message}</span>
    </p>
  );
}
