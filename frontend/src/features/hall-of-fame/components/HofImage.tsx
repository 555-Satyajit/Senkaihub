"use client";

import { useState } from "react";
import Image from "next/image";
import { ImageOff, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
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
          className={`object-cover ${card.spoiler ? "scale-110 blur-xl" : ""}`}
        />
      )}
      {card.spoiler && !isMissing && (
        <Badge
          variant="outline"
          className="absolute bottom-1.5 left-1.5 max-w-[calc(100%-0.75rem)] gap-1 border-accent/40 bg-background/80 text-accent"
        >
          <ShieldAlert aria-hidden="true" />
          <span className={compact ? "sr-only" : "truncate"}>Spoiler: {card.spoiler}</span>
        </Badge>
      )}
    </div>
  );
}
