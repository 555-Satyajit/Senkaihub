"use client";

import { useId } from "react";
import { SettingSwitch } from "@/components/settings/setting-switch";
import { SettingsCard } from "@/components/settings/settings-card";
import { SettingsSkeleton } from "@/components/settings/settings-skeleton";
import { NotificationMessage } from "../components/NotificationMessage";
import { showSaveError } from "../components/save-error";
import {
  useNotificationSettings,
  useSaveNotificationSettings,
} from "../hooks/use-notification-settings";
import { PushControlContainer } from "./PushControlContainer";

/** "Popups" on the settings page: this device, and how much popups say on all of them. */
export function PopupSettingsContainer() {
  const id = useId();
  const { settings, isError, retry } = useNotificationSettings();
  const save = useSaveNotificationSettings(showSaveError);

  if (isError) {
    return <NotificationMessage title="We couldn't load your settings" onRetry={retry} />;
  }
  if (!settings) return <SettingsSkeleton />;

  return (
    <>
      <PushControlContainer isInSettings />
      <SettingsCard title="Privacy">
        <SettingSwitch
          id={id}
          label="Hide details in popups"
          description="Popups only say “You have a new notification”."
          isOn={settings.hide_details}
          onChange={(isOn) => save({ hide_details: isOn })}
        />
      </SettingsCard>
    </>
  );
}
