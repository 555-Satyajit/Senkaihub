import { useId } from "react";
import Link from "next/link";
import { Checkbox } from "@/components/ui/checkbox";
import { FieldError } from "./FieldError";

interface TermsFieldProps {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  onBlur: () => void;
  inputRef: React.Ref<HTMLInputElement>;
  errorMessage?: string;
}

export function TermsField({ checked, onCheckedChange, onBlur, inputRef, errorMessage }: TermsFieldProps) {
  const errorId = `${useId()}-error`;

  return (
    <div className="flex flex-col gap-1.5">
      <label className="flex items-start gap-3 py-1 text-sm text-foreground cursor-pointer">
        <Checkbox
          name="acceptTerms"
          checked={checked}
          onCheckedChange={(next) => onCheckedChange(next === true)}
          onBlur={onBlur}
          inputRef={inputRef}
          required
          aria-invalid={errorMessage ? true : false}
          aria-describedby={errorMessage ? errorId : undefined}
          className="mt-0.5"
        />
        <span className="leading-snug">
          I agree to the{" "}
          <Link href="/terms" target="_blank" className="underline underline-offset-2 hover:text-primary">
            Terms of Service
          </Link>{" "}
          and{" "}
          <Link href="/privacy" target="_blank" className="underline underline-offset-2 hover:text-primary">
            Privacy Policy
          </Link>
          .
        </span>
      </label>
      {errorMessage && <FieldError id={errorId} message={errorMessage} />}
    </div>
  );
}
