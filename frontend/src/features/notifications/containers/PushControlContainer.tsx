"use client";

import { SettingsCard } from "@/components/settings/settings-card";
import { toast } from "@/components/ui/toast";
import { PushControl } from "../components/PushControl";
import { usePushDevice } from "../hooks/use-push-device";

const showError = () =>
  toast.add({ type: "error", title: "We couldn't change notifications on this device. Try again." });

interface PushControlContainerProps {
  /** In a card of its own on the settings page, instead of above the list. */
  isInSettings?: boolean;
}

/** Nothing while the server can't send pushes, or while the state isn't known yet. */
export function PushControlContainer({ isInSettings = false }: PushControlContainerProps) {
  const { state, isBusy, turnOn, turnOff } = usePushDevice();
  if (!state) return null;
  const control = (
    <PushControl
      state={state}
      isBusy={isBusy}
      isInCard={isInSettings}
      onChange={(isOn) => (isOn ? turnOn(showError) : turnOff(showError))}
    />
  );
  return isInSettings ? <SettingsCard title="This device">{control}</SettingsCard> : control;
}
