import { useId } from "react";
import type { UseFormRegisterReturn } from "react-hook-form";
import { Check, Dices, Loader2, User } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { USERNAME_HINT, USERNAME_MAX_LENGTH } from "../model/onboarding-schema";
import type { AvailabilityState } from "../model/username-availability";
import { FieldError } from "./FieldError";

interface UsernameFieldProps {
  registration: UseFormRegisterReturn<"username">;
  errorMessage?: string;
  availability: AvailabilityState;
  onSuggest: () => void;
}

function AvailabilityIcon({ status }: { status: AvailabilityState["status"] }) {
  if (status === "checking") return <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />;
  if (status === "available") return <Check aria-hidden="true" className="size-3.5 text-primary" />;
  return null;
}

export function UsernameField({ registration, errorMessage, availability, onSuggest }: UsernameFieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const statusId = `${id}-status`;
  // A server "taken"/"not allowed" answer is an error too, so it gets the error styling.
  const availabilityError = availability.status === "unavailable" ? availability.message : null;
  const shownError = errorMessage ?? availabilityError ?? undefined;
  const describedBy = [hintId, shownError ? errorId : statusId].join(" ");

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between">
        <Label htmlFor={id} className="text-xs font-semibold text-foreground uppercase tracking-wider">
          Username
        </Label>
        <button
          type="button"
          onClick={onSuggest}
          className="min-h-11 px-2 -mr-2 text-xs text-primary font-medium hover:underline flex items-center gap-1.5 rounded-md focus-visible:outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
        >
          <Dices aria-hidden="true" className="size-3.5" />
          Roll cool username
        </button>
      </div>
      <p id={hintId} className="text-xs text-muted-foreground">
        {USERNAME_HINT}
      </p>

      <div className="relative">
        <User
          aria-hidden="true"
          className="absolute left-3.5 top-1/2 -translate-y-1/2 size-4 text-muted-foreground pointer-events-none"
        />
        <Input
          id={id}
          type="text"
          {...registration}
          required
          maxLength={USERNAME_MAX_LENGTH}
          autoComplete="username"
          autoCorrect="off"
          autoCapitalize="none"
          spellCheck={false}
          enterKeyHint="next"
          aria-invalid={shownError ? true : false}
          aria-describedby={describedBy}
          className="h-12 pl-10 pr-24 rounded-xl bg-muted/50 border-border/80 text-base font-medium"
        />
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={onSuggest}
          className="absolute right-2.5 top-1/2 -translate-y-1/2 h-8 px-2.5 rounded-lg text-xs font-semibold border border-border/60"
        >
          Shuffle
        </Button>
      </div>

      {shownError ? (
        <FieldError id={errorId} message={shownError} />
      ) : (
        <p
          id={statusId}
          aria-live="polite"
          className="flex items-center gap-1.5 min-h-4 text-xs text-muted-foreground"
        >
          <AvailabilityIcon status={availability.status} />
          {availability.message}
        </p>
      )}
    </div>
  );
}
