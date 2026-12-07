"use client";

import { useId, useRef } from "react";
import Image from "next/image";
import { Check, Loader2, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Progress, ProgressLabel } from "@/components/ui/progress";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { BANNER_ACCEPT, isUploadBusy, type BannerUploadState } from "@/features/media";
import { BANNER_OPTIONS, DEFAULT_BANNER_URL, bannerLabel } from "../model/banners";

interface BannerPickerProps {
  value: string;
  onChange: (url: string) => void;
  /** The user's own uploaded banner (current or just processed), shown as an extra choice. */
  uploadedUrl: string | null;
  upload: BannerUploadState;
  onUploadFile: (file: File) => void;
  invalid?: boolean;
  describedBy?: string;
}

export function BannerPicker({
  value,
  onChange,
  uploadedUrl,
  upload,
  onUploadFile,
  invalid = false,
  describedBy,
}: BannerPickerProps) {
  const legendId = useId();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const busy = isUploadBusy(upload);
  const options = uploadedUrl ? [uploadedUrl, ...BANNER_OPTIONS] : BANNER_OPTIONS;

  return (
    <fieldset className="flex flex-col gap-2">
      <legend id={legendId} className="text-xs font-bold text-muted-foreground uppercase tracking-wider mb-2">
        Banner Cover
      </legend>
      <RadioGroup
        aria-labelledby={legendId}
        aria-describedby={describedBy}
        aria-invalid={invalid}
        value={value}
        onValueChange={(next) => onChange(String(next))}
        className="grid grid-cols-3 gap-2"
      >
        {options.map((url) => (
          <label
            key={url || "default"}
            className="relative aspect-[4/1] rounded-md overflow-hidden border border-border/60 bg-secondary cursor-pointer transition-all hover:border-border has-data-checked:border-primary has-data-checked:ring-2 has-data-checked:ring-primary/40 has-focus-visible:ring-3 has-focus-visible:ring-ring/50"
          >
            {url === DEFAULT_BANNER_URL ? (
              <span
                aria-hidden="true"
                className="absolute inset-0 bg-gradient-to-br from-primary/35 via-secondary to-accent/25"
              />
            ) : (
              <Image src={url} alt="" fill sizes="160px" className="object-cover" />
            )}
            {/* The radio stays focusable for keyboard and screen readers; the checkmark is the visual cue. */}
            <RadioGroupItem
              value={url}
              aria-label={url === uploadedUrl ? "Your uploaded banner" : bannerLabel(url)}
              className="sr-only"
            />
            {value === url && (
              <span
                aria-hidden="true"
                className="absolute top-1 right-1 size-4 rounded-full bg-primary text-primary-foreground flex items-center justify-center shadow-sm"
              >
                <Check className="size-2.5 stroke-3" />
              </span>
            )}
          </label>
        ))}
      </RadioGroup>

      <div className="flex flex-col gap-2 pt-1">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          disabled={busy}
          onClick={() => fileInputRef.current?.click()}
          className="h-8 w-fit text-xs gap-1.5 cursor-pointer"
        >
          {busy ? (
            <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
          ) : (
            <Upload aria-hidden="true" className="size-3.5" />
          )}
          Upload your own
        </Button>
        <input
          ref={fileInputRef}
          type="file"
          accept={BANNER_ACCEPT}
          hidden
          onChange={(event) => {
            const file = event.target.files?.[0];
            event.target.value = ""; // picking the same file again still fires change
            if (file) onUploadFile(file);
          }}
        />
        <BannerUploadStatus upload={upload} />
      </div>
    </fieldset>
  );
}

/** Polite live region: announces each step without moving focus. */
function BannerUploadStatus({ upload }: { upload: BannerUploadState }) {
  return (
    <div role="status" className="text-[11px] min-h-4">
      {upload.phase === "idle" && (
        <span className="text-muted-foreground">JPEG, PNG, or WebP up to 10 MB. We crop it to 4:1.</span>
      )}
      {upload.phase === "preparing" && <span className="text-muted-foreground">Preparing image…</span>}
      {upload.phase === "uploading" && (
        <Progress value={Math.round(upload.progress * 100)} className="gap-1.5">
          <ProgressLabel className="text-[11px] font-normal text-muted-foreground">
            Uploading… {Math.round(upload.progress * 100)}%
          </ProgressLabel>
        </Progress>
      )}
      {upload.phase === "processing" && <span className="text-muted-foreground">Processing your banner…</span>}
      {upload.phase === "ready" && (
        <span className="text-foreground">Banner ready. Save changes to use it.</span>
      )}
      {upload.phase === "failed" && <span className="text-destructive">{upload.message}</span>}
    </div>
  );
}
