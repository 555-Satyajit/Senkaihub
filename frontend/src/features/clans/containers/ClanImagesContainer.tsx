"use client";

import { useFormContext } from "react-hook-form";
import { ClanImageField } from "../components/ClanImageField";
import type { useClanImages } from "../hooks/use-clan-images";
import type { ClanFormValues } from "../model/create-clan-form";

type ImageKind = "crest" | "banner";

interface ClanImagesContainerProps {
  images: ReturnType<typeof useClanImages>;
  /** The images the clan has now, when editing. */
  current?: Record<ImageKind, string>;
  /** Called when the clan's current image should go. */
  onRemoveCurrent?: (kind: ImageKind) => void;
}

/** The crest and banner pickers of the clan form, tied to their uploads. */
export function ClanImagesContainer({ images, current, onRemoveCurrent }: ClanImagesContainerProps) {
  const {
    setError,
    clearErrors,
    formState: { errors },
  } = useFormContext<ClanFormValues>();

  return (["crest", "banner"] as const).map((kind) => {
    const { state, start, retry, reset } = images.uploads[kind];
    return (
      <ClanImageField
        key={kind}
        kind={kind}
        upload={state}
        currentUrl={current?.[kind]}
        error={errors.root?.[kind]?.message}
        onPick={(file) => {
          const problem = start(file);
          if (problem) setError(`root.${kind}`, { message: problem });
          else clearErrors(`root.${kind}`);
        }}
        onRetry={retry}
        onRemove={() => {
          // The first press takes back a new image; the clan's own one goes on the next.
          if (state.phase === "idle") onRemoveCurrent?.(kind);
          reset();
          clearErrors(`root.${kind}`);
        }}
      />
    );
  });
}
