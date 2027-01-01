"use client";

import { toast } from "@/components/ui/toast";
import { PushControl } from "../components/PushControl";
import { usePushDevice } from "../hooks/use-push-device";

const showError = () =>
  toast.add({ type: "error", title: "We couldn't change notifications on this device. Try again." });

/** Nothing while the server can't send pushes, or while the state isn't known yet. */
export function PushControlContainer() {
  const { state, isBusy, turnOn, turnOff } = usePushDevice();
  if (!state) return null;
  return (
    <PushControl
      state={state}
      isBusy={isBusy}
      onChange={(isOn) => (isOn ? turnOn(showError) : turnOff(showError))}
    />
  );
}
