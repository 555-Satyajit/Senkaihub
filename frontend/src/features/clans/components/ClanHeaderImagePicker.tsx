"use client";

import { useRef } from "react";
import Image from "next/image";
import { ImagePlus, Loader2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { FieldError } from "@/features/auth";
import { IMAGE_ACCEPT, isPostUploadBusy, type ClanUploadState } from "@/features/media";

interface ImageSlotHandlers {
  upload: ClanUploadState;
  error?: string;
  onPick: (file: File) => void;
  onRemove: () => void;
  onRetry: () => void;
}

interface ClanHeaderImagePickerProps {
  crest: ImageSlotHandlers;
  banner: ImageSlotHandlers;
}

/** Interactive banner + overlapping crest header for creating a clan. */
export function ClanHeaderImagePicker({ crest, banner }: ClanHeaderImagePickerProps) {
  const crestInput = useRef<HTMLInputElement>(null);
  const bannerInput = useRef<HTMLInputElement>(null);

  const crestBusy = isPostUploadBusy(crest.upload);
  const bannerBusy = isPostUploadBusy(banner.upload);
  const crestUrl = crest.upload.phase === "ready" ? crest.upload.imageUrl : "";
  const bannerUrl = banner.upload.phase === "ready" ? banner.upload.imageUrl : "";
  const crestError = crest.upload.phase === "failed" ? crest.upload.message : crest.error;
  const bannerError = banner.upload.phase === "failed" ? banner.upload.message : banner.error;

  return (
    <div className="flex flex-col gap-2">
      <div className="relative h-28 overflow-hidden rounded-lg bg-linear-to-br from-primary/30 via-secondary to-accent/20">
        {bannerUrl && (
          <Image src={bannerUrl} alt="Banner preview" fill sizes="520px" className="object-cover" />
        )}
        <div className="absolute top-2.5 right-2.5 flex items-center gap-1.5">
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={() => bannerInput.current?.click()}
            className="h-8 bg-background/80 text-foreground backdrop-blur-xs hover:bg-background/90"
          >
            {bannerBusy ? (
              <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
            ) : (
              <ImagePlus aria-hidden="true" className="size-3.5" />
            )}
            <span>{bannerUrl ? "Replace banner" : "Add banner"}</span>
          </Button>
          {(bannerUrl || banner.upload.phase !== "idle") && (
            <Button
              type="button"
              variant="secondary"
              size="icon-sm"
              aria-label="Remove banner"
              onClick={banner.onRemove}
              className="size-8 bg-background/80 text-foreground backdrop-blur-xs hover:bg-background/90"
            >
              <X aria-hidden="true" className="size-3.5" />
            </Button>
          )}
        </div>
      </div>

      <div className="-mt-8 flex items-end justify-between gap-3 px-3">
        <div className="flex items-end gap-3">
          <div className="relative flex size-16 shrink-0 items-center justify-center overflow-hidden rounded-lg border-4 border-popover bg-secondary text-muted-foreground">
            {crestBusy ? (
              <Loader2 aria-hidden="true" className="size-4 animate-spin" />
            ) : crestUrl ? (
              <Image src={crestUrl} alt="Crest preview" fill sizes="64px" className="object-cover" />
            ) : (
              <ImagePlus aria-hidden="true" className="size-4" />
            )}
          </div>
          <div className="flex items-center gap-1.5 pb-0.5">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => crestInput.current?.click()}
            >
              {crestUrl ? "Replace crest" : "Add crest"}
            </Button>
            {(crestUrl || crest.upload.phase !== "idle") && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                aria-label="Remove crest"
                onClick={crest.onRemove}
              >
                Remove
              </Button>
            )}
          </div>
        </div>
      </div>

      <Input
        ref={crestInput}
        type="file"
        accept={IMAGE_ACCEPT}
        tabIndex={-1}
        aria-hidden="true"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) crest.onPick(file);
        }}
      />
      <Input
        ref={bannerInput}
        type="file"
        accept={IMAGE_ACCEPT}
        tabIndex={-1}
        aria-hidden="true"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file) banner.onPick(file);
        }}
      />

      {crest.upload.phase === "uploading" && (
        <Progress aria-label="Crest upload" value={Math.round(crest.upload.progress * 100)} />
      )}
      {banner.upload.phase === "uploading" && (
        <Progress aria-label="Banner upload" value={Math.round(banner.upload.progress * 100)} />
      )}

      <p role="status" className="sr-only">
        {crestBusy && "Uploading crest"}
        {bannerBusy && "Uploading banner"}
      </p>

      {crestError && (
        <div role="alert" className="flex flex-wrap items-center gap-2">
          <FieldError id="create-clan-crest-error" message={crestError} />
          {crest.upload.phase === "failed" && crest.upload.canRetry && (
            <Button type="button" variant="outline" size="sm" onClick={crest.onRetry}>
              Try again
            </Button>
          )}
        </div>
      )}
      {bannerError && (
        <div role="alert" className="flex flex-wrap items-center gap-2">
          <FieldError id="create-clan-banner-error" message={bannerError} />
          {banner.upload.phase === "failed" && banner.upload.canRetry && (
            <Button type="button" variant="outline" size="sm" onClick={banner.onRetry}>
              Try again
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
