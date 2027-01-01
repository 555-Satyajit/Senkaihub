import Image from "next/image";
import { ChevronRight } from "lucide-react";
import { ClanCrest } from "@/features/clans";
import type { WarClan } from "../model/war";

interface SplitBannerProps {
  clan: Pick<WarClan, "tag" | "crest_url"> & { banner_url?: string };
  opponent: Pick<WarClan, "tag" | "crest_url"> | null;
  isFinal?: boolean;
}

/** Diagonal split-banner thumbnail showing this clan's banner + both clan crests. */
function SplitBanner({ clan, opponent, isFinal = false }: SplitBannerProps) {
  return (
    <div
      aria-hidden="true"
      className={`relative h-[56px] w-[98px] shrink-0 overflow-hidden rounded-[10px] bg-secondary sm:h-[64px] sm:w-[114px] ${
        isFinal ? "opacity-75 grayscale-[30%]" : ""
      }`}
    >
      {/* Left diagonal half: this clan's banner + crest */}
      <div className="absolute inset-0 bg-linear-to-br from-primary/70 via-primary/40 to-card">
        {clan.banner_url && (
          <Image src={clan.banner_url} alt="" fill sizes="114px" className="object-cover" />
        )}
        <div className="absolute inset-0 bg-background/35" />
      </div>

      {/* Right diagonal half: opponent surface */}
      <div
        className="absolute inset-0 bg-linear-to-br from-secondary via-card to-background [clip-path:polygon(58%_0,100%_0,100%_100%,42%_100%)]"
      />

      {/* Left crest */}
      <div className="absolute inset-y-0 left-0 flex w-1/2 items-center justify-center pr-1">
        <ClanCrest
          clan={clan}
          size={30}
          className="size-7 rounded-[7px] border border-background/60 bg-card/85 text-[10px] shadow-sm"
        />
      </div>

      {/* Right crest */}
      <div className="absolute inset-y-0 right-0 flex w-1/2 items-center justify-center pl-1">
        <ClanCrest
          clan={opponent ?? { tag: "–", crest_url: "" }}
          size={30}
          className="size-7 rounded-[7px] border border-background/60 bg-card/85 text-[10px] shadow-sm"
        />
      </div>
    </div>
  );
}

interface WarMatchRowProps {
  clan: Pick<WarClan, "name" | "tag" | "crest_url"> & { banner_url?: string };
  opponent: Pick<WarClan, "name" | "tag" | "crest_url"> | null;
  /** Ongoing status label (e.g. "Submission") or "Final" for finished wars. */
  statusLabel: string;
  /** Meta text shown beside the status pill (e.g. date, theme, or score). */
  meta: string;
  isFinal?: boolean;
  onOpen: () => void;
}

/** One borderless match row inspired by Apple TV Matches. */
export function WarMatchRow({
  clan,
  opponent,
  statusLabel,
  meta,
  isFinal = false,
  onOpen,
}: WarMatchRowProps) {
  const title = opponent ? `${clan.name} vs. ${opponent.name}` : `${clan.name} (Bye)`;

  return (
    <button
      type="button"
      onClick={onOpen}
      className="flex w-full cursor-pointer items-center gap-3.5 px-1 py-3.5 text-left transition-colors hover:bg-secondary/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      <SplitBanner clan={clan} opponent={opponent} isFinal={isFinal} />

      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <p className="truncate font-heading text-sm font-semibold text-foreground">{title}</p>
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5 text-xs">
          <span
            style={!isFinal ? { background: "var(--gradient-btn)" } : undefined}
            className={
              isFinal
                ? "inline-flex items-center rounded-[5px] border border-border/80 px-1.5 py-px text-[10px] font-semibold tracking-wide text-muted-foreground uppercase"
                : "inline-flex items-center rounded-[5px] px-1.5 py-px text-[10px] font-bold tracking-wide text-primary-foreground uppercase"
            }
          >
            {statusLabel}
          </span>
          <span className="truncate text-muted-foreground tabular-nums">{meta}</span>
        </div>
      </div>

      <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-muted-foreground/70" />
    </button>
  );
}
