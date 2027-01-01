"use client";

import { useId, useRef } from "react";
import Image from "next/image";
import { ImagePlus, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { FieldError } from "@/features/auth";
import { IMAGE_ACCEPT, isPostUploadBusy, type ClanUploadState } from "@/features/media";

interface ClanImageFieldProps {
  kind: "crest" | "banner";
  upload: ClanUploadState;
  /** The image the clan has now, when editing. */
  currentUrl?: string;
  onPick: (file: File) => void;
  /** Drops the chosen image or, when editing, the clan's current one. */
  onRemove: () => void;
  onRetry: () => void;
  error?: string;
}

const TEXT = {
  crest: { label: "Crest", hint: "Square, at least 256 × 256. Without one, the tag is shown." },
  banner: { label: "Banner", hint: "Wide, at least 800 × 200." },
};

/** Picks and uploads the crest or banner. The image goes straight to storage, not through the form. */
export function ClanImageField({
  kind,
  upload,
  currentUrl = "",
  onPick,
  onRemove,
  onRetry,
  error,
}: ClanImageFieldProps) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const { label, hint } = TEXT[kind];
  const busy = isPostUploadBusy(upload);
  const url = upload.phase === "ready" ? upload.imageUrl : currentUrl;
  const failure = upload.phase === "failed" ? upload.message : error;

  return (
    <div role="group" aria-labelledby={`${id}-label`} className="flex min-w-0 flex-col gap-2">
      <span id={`${id}-label`} className="text-sm font-medium">
        {label}
      </span>
      <div className={kind === "crest" ? "flex items-center gap-4" : "flex flex-col gap-3"}>
        <div
          className={`relative flex shrink-0 items-center justify-center overflow-hidden border border-border/40 bg-secondary/40 text-muted-foreground ${
            kind === "crest" ? "size-20 rounded-[12px]" : "aspect-4/1 w-full rounded-[12px]"
          }`}
        >
          {busy ? (
            <Loader2 aria-hidden="true" className="size-5 animate-spin" />
          ) : url ? (
            <Image
              src={url}
              alt={`${label} preview`}
              fill
              sizes={kind === "crest" ? "80px" : "560px"}
              className="object-cover"
            />
          ) : (
            <ImagePlus aria-hidden="true" className="size-5" />
          )}
        </div>
        <div className="flex min-w-0 flex-col gap-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              aria-label={`${url ? "Replace" : "Choose"} ${kind}`}
              aria-describedby={`${id}-hint`}
              onClick={() => input.current?.click()}
              className="h-8 rounded-[8px] px-3 text-xs"
            >
              {url ? "Replace" : "Choose image"}
            </Button>
            {(url || upload.phase !== "idle") && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                aria-label={`Remove ${kind}`}
                onClick={onRemove}
                className="h-8 rounded-[8px] px-2.5 text-xs text-muted-foreground hover:text-foreground"
              >
                Remove
              </Button>
            )}
          </div>
          <p id={`${id}-hint`} className="text-xs text-muted-foreground">
            {hint}
          </p>
        </div>
      </div>

      {/* Opened by the button above, which is what keyboards and screen readers reach. */}
      <Input
        ref={input}
        type="file"
        accept={IMAGE_ACCEPT}
        tabIndex={-1}
        aria-hidden="true"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = ""; // so the same file can be chosen again
          if (file) onPick(file);
        }}
      />

      {upload.phase === "uploading" && (
        <Progress aria-label={`${label} upload`} value={Math.round(upload.progress * 100)} />
      )}
      <p role="status" className="sr-only">
        {upload.phase === "uploading" && `Uploading ${kind}`}
        {upload.phase === "processing" && `Checking ${kind}`}
        {upload.phase === "ready" && `${label} ready`}
      </p>
      {failure && (
        <div role="alert" className="flex flex-wrap items-center gap-3">
          <FieldError id={`${id}-error`} message={failure} />
          {upload.phase === "failed" && upload.canRetry && (
            <Button type="button" variant="outline" size="sm" onClick={onRetry}>
              Try again
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
