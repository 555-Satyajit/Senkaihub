"use client";

import Image from "next/image";
import { RotateCw, X } from "lucide-react";
import {
  Attachment,
  AttachmentAction,
  AttachmentActions,
  AttachmentContent,
  AttachmentDescription,
  AttachmentMedia,
  AttachmentTitle,
} from "@/components/ui/attachment";
import type { ProofImage, ProofUploadState } from "@/features/media";

const ATTACHMENT_STATE = {
  uploading: "uploading",
  processing: "processing",
  ready: "done",
  failed: "error",
} as const;

function statusText(state: ProofUploadState): string {
  switch (state.phase) {
    case "uploading":
      return `Uploading… ${Math.round(state.progress * 100)}%`;
    case "processing":
      return "Checking your image…";
    case "ready":
      return "Ready";
    case "failed":
      return state.message;
  }
}

interface ProofImageRowProps {
  image: ProofImage;
  disabled: boolean;
  onRemove: () => void;
  onRetry: () => void;
}

export function ProofImageRow({ image, disabled, onRemove, onRetry }: ProofImageRowProps) {
  const { file, previewUrl, state } = image;
  return (
    <Attachment state={ATTACHMENT_STATE[state.phase]} className="w-full flex-nowrap">
      <AttachmentMedia variant="image">
        <Image src={previewUrl} alt="" width={40} height={40} unoptimized />
      </AttachmentMedia>
      <AttachmentContent>
        <AttachmentTitle>{file.name}</AttachmentTitle>
        <AttachmentDescription className="whitespace-normal">{statusText(state)}</AttachmentDescription>
        {/* Announces the result only; the percentage above would be read out continuously. */}
        <span role="status" className="sr-only">
          {state.phase === "ready" && `${file.name} is ready`}
          {state.phase === "failed" && `${file.name}: ${state.message}`}
        </span>
      </AttachmentContent>
      <AttachmentActions className="gap-1 pr-2">
        {state.phase === "failed" && state.canRetry && (
          <AttachmentAction
            type="button"
            size="icon-sm"
            aria-label={`Try ${file.name} again`}
            disabled={disabled}
            onClick={onRetry}
          >
            <RotateCw aria-hidden="true" />
          </AttachmentAction>
        )}
        <AttachmentAction
          type="button"
          size="icon-sm"
          aria-label={`Remove ${file.name}`}
          disabled={disabled}
          onClick={onRemove}
        >
          <X aria-hidden="true" />
        </AttachmentAction>
      </AttachmentActions>
    </Attachment>
  );
}
