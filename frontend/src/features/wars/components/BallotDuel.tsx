"use client";

import { useEffect, useRef, useState } from "react";
import Image from "next/image";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { useSideKeys } from "../hooks/use-side-keys";
import type { BallotDuel as Duel, BallotSide } from "../model/war";
import { BallotDrawing } from "./BallotDrawing";

const SIDES = ["left", "right"] as const;

interface BallotDuelProps {
  duel: Duel;
  /** How many are still to judge, this one included. */
  left: number;
  /** Takes the focus when it appears: the duel before it had it. */
  takesFocus: boolean;
  isVoting: boolean;
  onVote: (side: BallotSide) => void;
  onSkip: () => void;
}

/** Two drawings to choose from. Give it the duel's id as its key. */
export function BallotDuel({ duel, left, takesFocus, isVoting, onVote, onSkip }: BallotDuelProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  const buttons = useSideKeys();
  const [loaded, setLoaded] = useState<BallotSide[]>([]);
  const [hasFailed, setHasFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [open, setOpen] = useState<BallotSide | null>(null);
  const isShown = SIDES.every((side) => loaded.includes(side));

  useEffect(() => {
    if (takesFocus) heading.current?.focus({ preventScroll: true });
  }, [takesFocus]);

  const tryAgain = () => {
    setLoaded([]);
    setHasFailed(false);
    setAttempt(attempt + 1);
  };

  return (
    <section aria-labelledby="ballot-theme" className="flex min-w-0 flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-2">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
            Theme
          </p>
          <h2
            id="ballot-theme"
            ref={heading}
            tabIndex={-1}
            className="font-heading text-xl font-black tracking-tight break-words text-foreground outline-none sm:text-2xl"
          >
            {duel.theme}
          </h2>
        </div>
        <span
          role="status"
          className="inline-flex h-6 shrink-0 items-center rounded-[6px] border border-border/60 px-2.5 text-xs font-semibold text-muted-foreground tabular-nums"
        >
          {left} left
        </span>
      </div>

      {hasFailed ? (
        <div
          role="alert"
          className="flex flex-col items-center gap-3 rounded-[12px] border border-dashed border-border/60 px-4 py-12 text-center"
        >
          <p className="text-sm text-foreground">The drawings couldn&apos;t be loaded.</p>
          <Button type="button" variant="outline" onClick={tryAgain}>
            Try again
          </Button>
        </div>
      ) : (
        <div
          key={attempt}
          className="grid gap-6 md:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] md:items-start md:gap-4"
        >
          <BallotDrawing
            side="left"
            imageUrl={duel.left.image_url}
            isShown={isShown}
            isVoting={isVoting}
            buttonRef={buttons.left}
            onLoad={() => setLoaded((sides) => [...sides, "left"])}
            onError={() => setHasFailed(true)}
            onOpen={() => setOpen("left")}
            onChoose={() => onVote("left")}
          />
          <span
            aria-hidden="true"
            className="hidden self-center font-heading text-xs font-black tracking-widest text-muted-foreground/80 md:block md:pb-12"
          >
            VS
          </span>
          <BallotDrawing
            side="right"
            imageUrl={duel.right.image_url}
            isShown={isShown}
            isVoting={isVoting}
            buttonRef={buttons.right}
            onLoad={() => setLoaded((sides) => [...sides, "right"])}
            onError={() => setHasFailed(true)}
            onOpen={() => setOpen("right")}
            onChoose={() => onVote("right")}
          />
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/40 pt-4">
        <p className="text-xs text-muted-foreground max-md:hidden">
          Use left and right arrow keys to pick, then Enter to vote.
        </p>
        <Button
          type="button"
          variant="ghost"
          disabled={isVoting}
          onClick={onSkip}
          className="rounded-[8px] max-md:w-full"
        >
          Skip for now
        </Button>
      </div>

      <Dialog open={open !== null} onOpenChange={(isOpen) => !isOpen && setOpen(null)}>
        <DialogContent className="sm:max-w-[calc(100%-2rem)]">
          <DialogTitle>Drawing on the {open}</DialogTitle>
          {open && (
            <div className="relative h-[80vh]">
              <Image
                src={duel[open].image_url}
                alt={`Drawing on the ${open}`}
                fill
                sizes="100vw"
                className="object-contain"
              />
            </div>
          )}
        </DialogContent>
      </Dialog>
    </section>
  );
}
