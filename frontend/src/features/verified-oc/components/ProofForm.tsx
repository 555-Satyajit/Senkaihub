"use client";

import { useId, useRef } from "react";
import { ImagePlus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DialogClose, DialogFooter } from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { FieldError } from "@/features/auth";
import { IMAGE_ACCEPT, type ProofImage } from "@/features/media";
import { MAX_PROOF_IMAGES, PROOF_NOTE_MAX_LENGTH } from "../model/proof";
import { ProofImageRow } from "./ProofImageRow";

interface ProofFormProps {
  images: readonly ProofImage[];
  onAddImages: (files: File[]) => void;
  onRemoveImage: (key: number) => void;
  onRetryImage: (key: number) => void;
  note: string;
  onNoteChange: (note: string) => void;
  /** The last proof was rejected. */
  wasRejected: boolean;
  error: string | null;
  isSending: boolean;
  onSubmit: () => void;
}

export function ProofForm({
  images,
  onAddImages,
  onRemoveImage,
  onRetryImage,
  note,
  onNoteChange,
  wasRejected,
  error,
  isSending,
  onSubmit,
}: ProofFormProps) {
  const id = useId();
  const fileInput = useRef<HTMLInputElement>(null);
  const addButton = useRef<HTMLButtonElement>(null);
  const isFull = images.length >= MAX_PROOF_IMAGES;

  return (
    <form
      noValidate
      onSubmit={(event) => {
        event.preventDefault();
        onSubmit();
      }}
      className="flex min-w-0 flex-col gap-4"
    >
      {wasRejected && (
        <p className="rounded-lg border border-border bg-secondary/40 px-3 py-2 text-sm">
          Your last proof wasn’t enough to confirm this work. You can send different images.
        </p>
      )}

      <div role="group" aria-labelledby={`${id}-images`} className="flex min-w-0 flex-col gap-2">
        <span id={`${id}-images`} className="text-sm font-medium">
          Process images (1 to {MAX_PROOF_IMAGES})
        </span>
        <p id={`${id}-help`} className="text-xs text-muted-foreground">
          Sketches, layers or work in progress. JPEG, PNG or WebP, up to 10 MB each.
        </p>
        {images.map((image) => (
          <ProofImageRow
            key={image.key}
            image={image}
            disabled={isSending}
            onRetry={() => onRetryImage(image.key)}
            onRemove={() => {
              onRemoveImage(image.key);
              addButton.current?.focus(); // the button that had focus is gone
            }}
          />
        ))}
        <input
          ref={fileInput}
          type="file"
          accept={IMAGE_ACCEPT}
          multiple
          className="hidden"
          aria-label="Choose process images"
          onChange={(event) => {
            const files = Array.from(event.target.files ?? []);
            event.target.value = ""; // so choosing the same file again still fires a change
            if (files.length) onAddImages(files);
          }}
        />
        {/* aria-disabled, not disabled: it takes the focus when an image is removed. */}
        <Button
          ref={addButton}
          type="button"
          variant="outline"
          aria-disabled={isFull || isSending}
          aria-describedby={`${id}-help`}
          onClick={() => !isFull && !isSending && fileInput.current?.click()}
          className="min-h-11 aria-disabled:cursor-not-allowed aria-disabled:opacity-50"
        >
          <ImagePlus aria-hidden="true" />
          {images.length ? "Add another image" : "Add images"}
        </Button>
      </div>

      <div className="flex flex-col gap-2">
        <div className="flex items-baseline justify-between gap-2">
          <Label htmlFor={`${id}-note`}>Note (optional)</Label>
          <span id={`${id}-count`} className="text-xs text-muted-foreground tabular-nums">
            {note.length}/{PROOF_NOTE_MAX_LENGTH}
          </span>
        </div>
        <Textarea
          id={`${id}-note`}
          name="note"
          rows={3}
          maxLength={PROOF_NOTE_MAX_LENGTH}
          value={note}
          onChange={(event) => onNoteChange(event.target.value)}
          disabled={isSending}
          placeholder="Anything that helps us check it"
          aria-describedby={`${id}-count`}
          className="max-h-40"
        />
      </div>

      <div role="alert">{error && <FieldError id={`${id}-error`} message={error} />}</div>

      <DialogFooter>
        <DialogClose disabled={isSending} render={<Button type="button" variant="outline" />}>
          Cancel
        </DialogClose>
        <Button type="submit" disabled={isSending}>
          {isSending ? "Sending…" : "Send proof"}
        </Button>
      </DialogFooter>
    </form>
  );
}
