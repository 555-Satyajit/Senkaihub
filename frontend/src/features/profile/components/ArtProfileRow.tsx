"use client";

import { useState } from "react";
import { BadgeCheck, CircleX, Clock, ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { ArtistLinkView } from "../model/artist-links";
import { CopyCodeButton } from "./CopyCodeButton";

const STATUS_STYLES = {
  pending: { icon: Clock, className: "border-border text-muted-foreground" },
  verified: { icon: BadgeCheck, className: "border-accent/40 bg-accent/15 text-accent" },
  rejected: { icon: CircleX, className: "border-destructive/40 bg-destructive/10 text-destructive" },
} as const;

interface ArtProfileRowProps {
  link: ArtistLinkView;
  /** Resolves to null on success, or to the error text to show. */
  onRemove: () => Promise<string | null>;
}

export function ArtProfileRow({ link, onRemove }: ArtProfileRowProps) {
  const [step, setStep] = useState<"idle" | "confirm" | "removing">("idle");
  const [error, setError] = useState<string | null>(null);
  const { icon: StatusIcon, className: statusClassName } = STATUS_STYLES[link.status];

  const handleRemove = async () => {
    if (step === "idle") {
      setStep("confirm");
      return;
    }
    setStep("removing");
    const failure = await onRemove();
    setError(failure);
    setStep("idle");
  };

  return (
    <li className="flex flex-col gap-3 rounded-lg border border-border bg-secondary/30 p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs text-muted-foreground">{link.platform}</p>
          <a
            href={link.profileUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center gap-1.5 text-sm font-semibold text-foreground hover:underline"
          >
            <span className="truncate">{link.handle}</span>
            <ExternalLink role="img" aria-label="Opens in a new tab" className="size-3.5 shrink-0" />
          </a>
        </div>
        <Badge variant="outline" className={statusClassName}>
          <StatusIcon aria-hidden="true" />
          {link.statusLabel}
        </Badge>
      </div>

      {link.code && <CopyCodeButton code={link.code} />}
      <p className="text-xs leading-relaxed text-muted-foreground">{link.hint}</p>

      {error && (
        <p role="alert" className="text-xs text-destructive">
          {error}
        </p>
      )}
      <div className="flex items-center gap-2">
        {/* One button for both steps, so keyboard focus stays put when it asks to confirm. */}
        <Button
          type="button"
          size="sm"
          variant={step === "idle" ? "ghost" : "destructive"}
          disabled={step === "removing"}
          onClick={handleRemove}
          aria-label={`${step === "idle" ? "Remove" : "Confirm removing"} ${link.platform} ${link.handle}`}
        >
          {step === "idle" ? "Remove" : step === "confirm" ? "Confirm removing" : "Removing…"}
        </Button>
        {step === "confirm" && (
          <Button type="button" size="sm" variant="ghost" onClick={() => setStep("idle")}>
            Cancel
          </Button>
        )}
      </div>
    </li>
  );
}
