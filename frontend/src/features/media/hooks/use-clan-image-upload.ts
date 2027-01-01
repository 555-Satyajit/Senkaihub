"use client";

import {
  confirmClanUpload,
  fetchClanUploadStatus,
  startClanUpload,
  type ClanImageKind,
  type ClanUploadStatus,
} from "../api/media-api";
import { stateFromClanStatus, type ReadyClanImage } from "../model/post-upload-state";
import { useImageUpload, type ImageUploadSteps } from "./use-image-upload";

const stepsFor = (kind: ClanImageKind): ImageUploadSteps<ClanUploadStatus, ReadyClanImage> => ({
  name: "clan-upload",
  start: (file) => startClanUpload(kind, file),
  confirm: confirmClanUpload,
  fetchStatus: fetchClanUploadStatus,
  toState: stateFromClanStatus,
});

const CLAN_IMAGES = { crest: stepsFor("crest"), banner: stepsFor("banner") };

/** Uploads a clan's crest or banner. Creating or saving the clan then takes its `uploadId`. */
export function useClanImageUpload(kind: ClanImageKind) {
  return useImageUpload(CLAN_IMAGES[kind]);
}

export type ClanImageUpload = ReturnType<typeof useClanImageUpload>;
