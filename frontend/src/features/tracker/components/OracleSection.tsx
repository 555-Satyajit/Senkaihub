"use client";

import { Button } from "@/components/ui/button";

const ORACLE_MIN_SERIES = 3;

interface OracleSectionProps {
  totalTracked: number;
  onOpenAkashic: () => void;
}

/** Minimal Oracle unlock and status view until recommendation picks go live. */
export function OracleSection({ totalTracked, onOpenAkashic }: OracleSectionProps) {
  const isReady = totalTracked >= ORACLE_MIN_SERIES;
  const loggedTowardGoal = Math.min(totalTracked, ORACLE_MIN_SERIES);
  const progressPercent = Math.round((loggedTowardGoal / ORACLE_MIN_SERIES) * 100);

  return (
    <section
      aria-labelledby="oracle-heading"
      className="mx-auto flex w-full max-w-md flex-col items-start gap-4 py-8 sm:py-12"
    >
      <div className="space-y-1.5">
        <h2
          id="oracle-heading"
          className="font-heading text-lg font-bold tracking-tight text-foreground"
        >
          {isReady ? "Your Journal is ready for Oracle" : "Log a few series to wake Oracle"}
        </h2>
        <p className="text-sm leading-relaxed text-muted-foreground">
          {isReady
            ? `You have ${totalTracked} series in your Journal. Personalized anime and manga predictions are on the way.`
            : "Oracle predicts your next anime and manga from what you watch and read in your Journal."}
        </p>
      </div>

      {!isReady && (
        <div className="flex w-full flex-col gap-1.5">
          <div className="flex items-center justify-between text-xs text-muted-foreground tabular-nums">
            <span>Journal progress</span>
            <span className="font-semibold text-foreground">
              {loggedTowardGoal} / {ORACLE_MIN_SERIES} logged
            </span>
          </div>
          <div
            role="progressbar"
            aria-valuenow={loggedTowardGoal}
            aria-valuemin={0}
            aria-valuemax={ORACLE_MIN_SERIES}
            aria-label="Series logged for Oracle"
            className="h-1.5 w-full overflow-hidden rounded-full bg-secondary"
          >
            <div
              className="h-full rounded-full bg-primary transition-all duration-300"
              style={{ width: `${progressPercent}%` }}
            />
          </div>
        </div>
      )}

      <Button
        type="button"
        size="sm"
        onClick={onOpenAkashic}
        className="h-9 rounded-[8px] px-4 text-xs font-semibold"
      >
        Browse Akashic Records
      </Button>
    </section>
  );
}
