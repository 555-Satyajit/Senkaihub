import type { Ref } from "react";
import Image from "next/image";
import { Maximize2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { BallotSide } from "../model/war";

/** Shared with the drawings loaded ahead, so that both ask for the same file. */
export const DRAWING_SIZES = "(min-width: 768px) 45vw, 100vw";

interface BallotDrawingProps {
  side: BallotSide;
  imageUrl: string;
  /** Both drawings are there. Until then neither shows, so a fast one gets no advantage. */
  isShown: boolean;
  isVoting: boolean;
  buttonRef: Ref<HTMLButtonElement>;
  onLoad: () => void;
  onError: () => void;
  onOpen: () => void;
  onChoose: () => void;
}

/** One side of a duel: its drawing and the button that votes for it. */
export function BallotDrawing({
  side,
  imageUrl,
  isShown,
  isVoting,
  buttonRef,
  onLoad,
  onError,
  onOpen,
  onChoose,
}: BallotDrawingProps) {
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <button
        type="button"
        disabled={!isShown}
        onClick={onOpen}
        className={`relative block aspect-square max-h-[60vh] w-full cursor-zoom-in overflow-hidden rounded-[12px] border border-border/40 bg-secondary/30 focus-visible:ring-3 focus-visible:ring-ring focus-visible:outline-none md:aspect-4/5 ${
          isShown ? "" : "animate-pulse motion-reduce:animate-none"
        }`}
      >
        <Image
          src={imageUrl}
          alt={`Drawing on the ${side}`}
          fill
          loading="eager"
          sizes={DRAWING_SIZES}
          onLoad={onLoad}
          onError={onError}
          className={`object-contain ${isShown ? "" : "invisible"}`}
        />
        <span className="sr-only">Show it full size</span>
        {isShown && (
          <Maximize2
            aria-hidden="true"
            className="absolute right-2.5 bottom-2.5 size-7 rounded-[7px] bg-background/80 p-1.5 text-foreground backdrop-blur-sm"
          />
        )}
      </button>
      <Button
        ref={buttonRef}
        type="button"
        size="lg"
        aria-label={`Choose this one: drawing on the ${side}`}
        // Keeps the focus: the keys may get here before the drawings do.
        focusableWhenDisabled
        disabled={!isShown || isVoting}
        style={{ background: "var(--gradient-btn)" }}
        // The second half of a double click may land on the next duel.
        onClick={(event) => {
          if (event.detail <= 1) onChoose();
        }}
        className="h-11 w-full rounded-[10px] border-0 font-semibold text-primary-foreground aria-disabled:opacity-50"
      >
        Choose this one
      </Button>
    </div>
  );
}
