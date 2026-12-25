"use client";

import { BadgeCheck, ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { ApexChampionBadge, ApexGalleryBadge } from "@/features/hall-of-fame";
import { isWebUrl } from "@/lib/web-url";
import type { PostItem } from "../model/feed-types";

type PostBadgesProps = Pick<
  PostItem,
  "isApexGallery" | "apexChampion" | "provenance" | "sourceUrl" | "isVerifiedOc"
>;

const BADGE = "gap-1 px-2 py-0.5 text-[11px] font-semibold";

/** The badges beside the author's name, the same on feed cards and the post page. */
export function PostBadges({
  isApexGallery,
  apexChampion,
  provenance,
  sourceUrl,
  isVerifiedOc,
}: PostBadgesProps) {
  return (
    <>
      {isApexGallery && <ApexGalleryBadge />}
      {apexChampion && <ApexChampionBadge champion={apexChampion} size="sm" />}
      {isVerifiedOc && (
        <Badge variant="outline" className={`border-primary/40 bg-primary/10 text-foreground ${BADGE}`}>
          <BadgeCheck aria-hidden="true" className="text-primary" />
          Verified OC
        </Badge>
      )}
      {provenance === "repost" && <RepostBadge sourceUrl={sourceUrl} />}
      {(provenance === "ai_assisted" || provenance === "ai_generated") && (
        <Badge variant="secondary" className={BADGE}>
          <span aria-hidden="true">AI</span>
          <span className="sr-only">
            {provenance === "ai_generated" ? "AI-generated" : "AI-assisted"}
          </span>
        </Badge>
      )}
    </>
  );
}

function RepostBadge({ sourceUrl }: { sourceUrl?: string }) {
  if (!sourceUrl || !isWebUrl(sourceUrl)) {
    return (
      <Badge variant="secondary" className={BADGE}>
        Repost
      </Badge>
    );
  }
  return (
    <Badge
      variant="secondary"
      className={BADGE}
      render={<a href={sourceUrl} target="_blank" rel="nofollow noopener ugc" />}
    >
      Repost · Source
      <ExternalLink aria-hidden="true" />
      <span className="sr-only">(opens in a new tab)</span>
    </Badge>
  );
}
