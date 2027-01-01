import { useId } from "react";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import type { PushState } from "../model/push-state";

const HELP: Record<PushState, string> = {
  "needs-install":
    "On iPhone and iPad this needs the app. Tap Share, then Add to Home Screen. Open SenkaiHub from there and turn on notifications here.",
  off: "Turn on notifications to get popups here, even when SenkaiHub is closed.",
  on: "On. You get popups here, even when SenkaiHub is closed.",
  blocked:
    "Your browser blocks them. Open the site settings beside the address, allow notifications for SenkaiHub, then reload this page.",
  unsupported: "This browser can't show notifications from SenkaiHub.",
};

interface PushControlProps {
  state: PushState;
  isBusy: boolean;
  /** A row of a settings card, which draws the lines and has bolder names. */
  isInCard?: boolean;
  onChange: (isOn: boolean) => void;
}

/** Popups on this device: a switch, or why there is none. */
export function PushControl({ state, isBusy, isInCard = false, onChange }: PushControlProps) {
  const id = useId();
  const hasSwitch = state === "on" || state === "off";

  return (
    <div
      className={
        isInCard
          ? "flex items-center justify-between gap-4 px-3.5 py-3"
          : "flex items-start justify-between gap-4 border-b border-border/40 px-4 py-3"
      }
    >
      <div className={isInCard ? "min-w-0" : "flex min-w-0 flex-col gap-1"}>
        {hasSwitch ? (
          <Label htmlFor={id} className={`cursor-pointer leading-normal ${isInCard ? "font-semibold" : ""}`}>
            Notifications on this device
          </Label>
        ) : (
          <p className={`text-sm ${isInCard ? "font-semibold" : "font-medium"}`}>Notifications on this device</p>
        )}
        <p
          id={`${id}-help`}
          role="status"
          className="text-xs leading-relaxed text-muted-foreground"
        >
          {HELP[state]}
        </p>
      </div>
      {hasSwitch && (
        <Switch
          id={id}
          checked={state === "on"}
          onCheckedChange={onChange}
          // Not disabled, which would take the keyboard focus away.
          readOnly={isBusy}
          aria-busy={isBusy}
          aria-describedby={`${id}-help`}
          className={`cursor-pointer ${isInCard ? "" : "mt-0.5"}`}
        />
      )}
    </div>
  );
}
