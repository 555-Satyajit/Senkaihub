"use client";

import Image from "next/image";
import { Loader2, ShieldAlert, X } from "lucide-react";
import {
  Attachment,
  AttachmentAction,
  AttachmentActions,
  AttachmentContent,
  AttachmentDescription,
  AttachmentMedia,
  AttachmentTitle,
} from "@/components/ui/attachment";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import type { PostUploadState } from "@/features/media";

interface PostImageAttachmentProps {
  previewUrl: string;
  fileName: string;
  fileSize: string;
  upload: PostUploadState;
  /** The spoiler threshold when the post is marked as a spoiler. */
  spoilerFor: string | null;
  /** While posting, the image can't be changed. */
  disabled: boolean;
  onOpenPreview: () => void;
  onReplace: () => void;
  onRemove: () => void;
  onRetry: () => void;
}

const ATTACHMENT_STATE = {
  idle: "idle",
  uploading: "uploading",
  processing: "processing",
  ready: "done",
  failed: "error",
} as const;

function statusText(upload: PostUploadState, fileSize: string): string {
  switch (upload.phase) {
    case "uploading":
      return `Uploading… ${Math.round(upload.progress * 100)}%`;
    case "processing":
      return "Checking your image…";
    case "ready":
      return `Ready to post · ${fileSize}`;
    case "failed":
      return "Not uploaded";
    default:
      return fileSize;
  }
}

/** The chosen image with its upload progress, result, and the replace, remove and retry actions. */
export function PostImageAttachment({
  previewUrl,
  fileName,
  fileSize,
  upload,
  spoilerFor,
  disabled,
  onOpenPreview,
  onReplace,
  onRemove,
  onRetry,
}: PostImageAttachmentProps) {
  const uploading = upload.phase === "uploading";

  return (
    <div className="flex min-w-0 flex-col gap-2.5">
      <button
        type="button"
        onClick={onOpenPreview}
        aria-label="View full image"
        className="relative block aspect-16/10 max-h-[240px] w-full cursor-zoom-in overflow-hidden rounded-[12px] border border-border/40 bg-secondary/40 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none sm:max-h-[360px]"
      >
        <Image
          src={previewUrl}
          alt={fileName}
          fill
          unoptimized
          className={`object-cover transition-all ${spoilerFor ? "scale-105 blur-md" : ""}`}
        />
        {spoilerFor && (
          <span className="absolute inset-0 flex flex-col items-center justify-center gap-1.5 bg-background/70 p-4 text-center">
            <ShieldAlert aria-hidden="true" className="size-7 text-primary" />
            <span className="text-xs font-semibold text-foreground">
              Spoiler Protected ({spoilerFor})
            </span>
          </span>
        )}
      </button>

      <Attachment state={ATTACHMENT_STATE[upload.phase]} className="w-full">
        <AttachmentMedia variant="image">
          <Image src={previewUrl} alt="" width={40} height={40} unoptimized />
        </AttachmentMedia>
        <AttachmentContent>
          <AttachmentTitle className="truncate">{fileName}</AttachmentTitle>
          <AttachmentDescription className="flex items-center gap-1.5">
            {upload.phase === "processing" && (
              <Loader2 aria-hidden="true" className="size-3.5 shrink-0 animate-spin" />
            )}
            {statusText(upload, fileSize)}
          </AttachmentDescription>
        </AttachmentContent>
        <AttachmentActions>
          <Button type="button" variant="secondary" size="sm" disabled={disabled} onClick={onReplace}>
            Replace
          </Button>
          <AttachmentAction aria-label="Remove image" disabled={disabled} onClick={onRemove}>
            <X aria-hidden="true" />
          </AttachmentAction>
        </AttachmentActions>
      </Attachment>

      {uploading && <Progress aria-label="Image upload" value={Math.round(upload.progress * 100)} />}

      {/* Announces each step once; the percentage above would be read out continuously. */}
      <p role="status" className="sr-only">
        {uploading && "Uploading image"}
        {upload.phase === "processing" && "Checking your image"}
        {upload.phase === "ready" && "Image ready"}
      </p>

      {upload.phase === "failed" && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm text-foreground"
        >
          <p className="min-w-0">
            {upload.message} {!upload.canRetry && "Replace or remove it to post."}
          </p>
          {upload.canRetry && (
            <Button type="button" variant="outline" size="sm" onClick={onRetry}>
              Try again
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
