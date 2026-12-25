"use client";

import { useEffect, useRef, useState } from "react";
import { Check, Copy } from "lucide-react";
import { Button } from "@/components/ui/button";

const FEEDBACK_MS = 2000;

/** Shows a verification code with a copy button. A failed copy says so; the code stays selectable. */
export function CopyCodeButton({ code }: { code: string }) {
  const [feedback, setFeedback] = useState<"" | "Copied" | "Copy failed">("");
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);

  const copy = async () => {
    clearTimeout(timer.current);
    try {
      await navigator.clipboard.writeText(code);
      setFeedback("Copied");
    } catch {
      setFeedback("Copy failed");
    }
    timer.current = setTimeout(() => setFeedback(""), FEEDBACK_MS);
  };

  return (
    <div className="flex items-center gap-2">
      <code className="rounded-md border border-border bg-background px-3 py-1.5 font-mono text-sm text-foreground select-all">
        {code}
      </code>
      <Button type="button" variant="outline" size="icon-sm" onClick={copy} aria-label="Copy verification code">
        {feedback === "Copied" ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
      </Button>
      {/* Always mounted and outside the button, so screen readers announce the result. */}
      <span role="status" className="text-xs text-muted-foreground">
        {feedback}
      </span>
    </div>
  );
}
