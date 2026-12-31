"use client";

import { isPostUploadBusy, useClanImageUpload } from "@/features/media";

/** The crest and banner uploads of one form. Unmounting the form cancels them. */
export function useClanImages() {
  const crest = useClanImageUpload("crest");
  const banner = useClanImageUpload("banner");
  const uploads = { crest, banner };
  const idOf = ({ state }: typeof crest) => (state.phase === "ready" ? state.uploadId : null);

  return {
    uploads,
    isBusy: isPostUploadBusy(crest.state) || isPostUploadBusy(banner.state),
    /** The first image whose upload failed and is still shown as such. */
    failed: (["crest", "banner"] as const).find((kind) => uploads[kind].state.phase === "failed") ?? null,
    uploadIds: { crest: idOf(crest), banner: idOf(banner) },
  };
}
