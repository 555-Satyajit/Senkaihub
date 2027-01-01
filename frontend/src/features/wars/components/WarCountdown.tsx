import { Clock } from "lucide-react";
import { countdownText, localTime } from "../model/war-clock";

interface WarCountdownProps {
  label: string;
  /** The moment itself, from the API. */
  at: number;
  /** Milliseconds by the server's clock; null before the page's clock runs, 0 when it is due. */
  timeLeft: number | null;
}

/** Counts down to a moment, which it also gives in the viewer's own time. */
export function WarCountdown({ label, at, timeLeft }: WarCountdownProps) {
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-muted-foreground">
      <Clock aria-hidden="true" className="size-4 shrink-0 text-accent" />
      {timeLeft === 0 ? (
        <strong role="status" className="font-semibold text-foreground">
          Updating…
        </strong>
      ) : (
        <>
          <span>
            {label}{" "}
            <strong className="font-semibold text-foreground tabular-nums">
              {timeLeft === null ? "…" : countdownText(timeLeft)}
            </strong>
          </span>
          {timeLeft !== null && (
            <time dateTime={new Date(at).toISOString()}>({localTime(at)})</time>
          )}
        </>
      )}
    </p>
  );
}
