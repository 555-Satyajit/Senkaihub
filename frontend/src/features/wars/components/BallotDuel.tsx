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
    <section aria-labelledby="ballot-theme" className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
        <div className="min-w-0">
          <p className="text-xs font-semibold text-muted-foreground">Theme</p>
          <h2
            id="ballot-theme"
            ref={heading}
            tabIndex={-1}
            className="font-heading text-xl font-black break-words text-foreground outline-none sm:text-2xl"
          >
            {duel.theme}
          </h2>
        </div>
        <p role="status" className="text-sm font-semibold text-muted-foreground tabular-nums">
          {left} left
        </p>
      </div>

      {hasFailed ? (
        <div
          role="alert"
          className="flex flex-col items-center gap-3 rounded-lg border border-dashed border-border/60 px-4 py-12 text-center"
        >
          <p className="text-sm text-foreground">The drawings couldn&apos;t be loaded.</p>
          <Button type="button" variant="outline" onClick={tryAgain}>
            Try again
          </Button>
        </div>
      ) : (
        <div key={attempt} className="grid gap-5 md:grid-cols-2">
          {SIDES.map((side) => (
            <BallotDrawing
              key={side}
              side={side}
              imageUrl={duel[side].image_url}
              isShown={isShown}
              isVoting={isVoting}
              buttonRef={buttons[side]}
              onLoad={() => setLoaded((sides) => [...sides, side])}
              onError={() => setHasFailed(true)}
              onOpen={() => setOpen(side)}
              onChoose={() => onVote(side)}
            />
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-muted-foreground max-md:hidden">
          Use the left and right arrow keys to pick, then Enter to vote.
        </p>
        <Button type="button" variant="ghost" disabled={isVoting} onClick={onSkip} className="max-md:w-full">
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
