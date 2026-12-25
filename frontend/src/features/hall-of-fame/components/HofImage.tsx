"use client";

import { useState } from "react";
import Image from "next/image";
import { Eye, EyeOff, ImageOff, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { HofCard } from "../model/hof-entry";

/** A winner's picture, or an icon when it has none (text posts) or its file is gone. */
export function HofImage({
  card,
  className,
  compact = false,
}: {
  card: HofCard;
  className: string;
  /** For thumbnails too small to spell out the spoiler warning. */
  compact?: boolean;
}) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  // By URL, so another period's winner at the same rank starts blurred again.
  const [revealedUrl, setRevealedUrl] = useState<string | null>(null);
  const isRevealed = revealedUrl === card.imageUrl;
  const isMissing = !card.imageUrl || failedUrl === card.imageUrl;

  return (
    <div className={`relative overflow-hidden rounded-lg bg-secondary ${className}`}>
      {isMissing ? (
        <span className="flex size-full items-center justify-center text-muted-foreground">
          <ImageOff aria-hidden="true" className="size-6" />
        </span>
      ) : (
        // The title next to it names the artwork, so the picture adds nothing for screen readers.
        <Image
          src={card.imageUrl}
          alt=""
          fill
          unoptimized
          placeholder={card.blurDataUrl ? "blur" : "empty"}
          blurDataURL={card.blurDataUrl || undefined}
          onError={() => setFailedUrl(card.imageUrl)}
          className={`object-cover ${card.spoiler && !isRevealed ? "scale-110 blur-xl" : ""}`}
        />
      )}
      {card.spoiler && !isRevealed && !isMissing && (
        <Badge
          variant="outline"
          className="absolute bottom-1.5 left-1.5 max-w-[calc(100%-0.75rem)] gap-1 border-accent/40 bg-background/80 text-accent"
        >
          <ShieldAlert aria-hidden="true" />
          <span className={compact ? "sr-only" : "truncate"}>{card.spoiler}</span>
        </Badge>
      )}
      {/* A live post is revealed on its own page; without one, this is the only way to see it. */}
      {card.spoiler && !card.postHref && !isMissing && (
        <Button
          type="button"
          variant="secondary"
          size={compact ? "icon-xs" : "sm"}
          aria-label={`${isRevealed ? "Hide" : "Reveal"} spoiler image: ${card.title}`}
          onClick={() => setRevealedUrl(isRevealed ? null : card.imageUrl)}
          className="absolute top-1.5 right-1.5"
        >
          {isRevealed ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
          {!compact && (isRevealed ? "Hide" : "Reveal")}
        </Button>
      )}
    </div>
  );
}
