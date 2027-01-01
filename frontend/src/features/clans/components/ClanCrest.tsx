import Image from "next/image";
import { cn } from "@/lib/utils";

interface ClanCrestProps {
  clan: { tag: string; crest_url: string };
  /** The drawn size in pixels; `className` sets the box. */
  size: number;
  className?: string;
  /** For a crest at the top of the page, which should load before other images. */
  preload?: boolean;
}

/** A clan's crest, or its tag on a tile. Decorative: the clan's name always stands beside it. */
export function ClanCrest({ clan, size, className, preload = false }: ClanCrestProps) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "relative flex shrink-0 items-center justify-center overflow-hidden rounded-lg bg-primary/20 font-heading font-black text-primary uppercase select-none",
        className,
      )}
    >
      {clan.crest_url ? (
        <Image
          src={clan.crest_url}
          alt=""
          fill
          sizes={`${size}px`}
          preload={preload}
          className="object-cover"
        />
      ) : (
        clan.tag
      )}
    </span>
  );
}
