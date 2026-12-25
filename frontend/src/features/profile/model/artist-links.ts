import { z } from "zod";
import { ApiRequestError } from "@/lib/api/errors";
import type { ArtistLink } from "../api/artist-links-api";

/** Mirrors MAX_ARTIST_LINKS in backend apps/users/artist_link_services.py. */
export const MAX_ARTIST_LINKS = 5;

// Only catches obvious mistakes; the server decides which links it accepts.
export const addArtistLinkSchema = z.object({
  profileUrl: z
    .string()
    .trim()
    .min(1, "Paste the link to your art profile.")
    .regex(/^(https?:\/\/|$)/i, "The link must start with https://."),
});

export type AddArtistLinkValues = z.infer<typeof addArtistLinkSchema>;

const PLATFORM_LABELS: Record<ArtistLink["platform"], string> = {
  pixiv: "Pixiv",
  x: "X",
  bluesky: "Bluesky",
  other: "Other site",
};

const STATUS_VIEWS: Record<ArtistLink["status"], { label: string; hint: string }> = {
  pending: {
    label: "Pending",
    hint: "Put this code in that profile's bio. An admin checks it before approving the link.",
  },
  verified: { label: "Verified", hint: "You can take the code out of your bio now." },
  rejected: {
    label: "Rejected",
    hint: "We couldn't confirm this profile. Remove the link, add it again, and use the new code.",
  },
};

export interface ArtistLinkView {
  id: number;
  platform: string;
  handle: string;
  profileUrl: string;
  status: ArtistLink["status"];
  statusLabel: string;
  hint: string;
  /** The code to put in the bio, only while it is still needed. */
  code: string | null;
}

export function toArtistLinkView(link: ArtistLink): ArtistLinkView {
  const status = STATUS_VIEWS[link.status];
  return {
    id: link.id,
    platform: PLATFORM_LABELS[link.platform],
    handle: link.platform === "x" || link.platform === "bluesky" ? `@${link.handle}` : link.handle,
    profileUrl: link.profile_url,
    status: link.status,
    statusLabel: status.label,
    hint: status.hint,
    code: link.status === "pending" ? link.verification_code : null,
  };
}

/** The text to show when adding or removing a link fails. */
export function artistLinkErrorMessage(error: unknown): string {
  if (error instanceof ApiRequestError) {
    if (error.status === 401) return "Your session has ended. Sign in again.";
    if (error.body && error.status < 500) return error.body.message;
  }
  return "Something went wrong. Check your connection and try again.";
}
