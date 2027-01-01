"use client";

import { useId, useState } from "react";
import { SettingSelect } from "@/components/settings/setting-select";
import { SettingSwitch } from "@/components/settings/setting-switch";
import { SettingsCard } from "@/components/settings/settings-card";
import { SettingsSkeleton } from "@/components/settings/settings-skeleton";
import { NotificationMessage } from "../components/NotificationMessage";
import { QuietHoursFields } from "../components/QuietHoursFields";
import { showSaveError } from "../components/save-error";
import {
  useHasEnded,
  useNotificationSettings,
  useSaveNotificationSettings,
} from "../hooks/use-notification-settings";
import { PAUSE_LABELS, pauseView, type PauseChoice, type QuietHours } from "../model/notification-settings";

const PAUSES: PauseChoice[] = ["off", "1h", "8h", "until_on"];

/** "Pause and quiet hours" on the settings page: when popups may appear, on all devices. */
export function PopupTimesContainer() {
  const id = useId();
  const [failures, setFailures] = useState(0);
  const { settings, isError, retry } = useNotificationSettings();
  const hasEnded = useHasEnded(settings?.pause.until ?? null);
  const save = useSaveNotificationSettings(() => {
    setFailures((count) => count + 1);
    showSaveError();
  });

  if (isError) {
    return <NotificationMessage title="We couldn't load your settings" onRetry={retry} />;
  }
  if (!settings) return <SettingsSkeleton />;

  const pause = pauseView(settings, hasEnded);
  const quietHours = settings.quiet_hours;
  // The times are meant on the clock of whoever sets them.
  const saveQuietHours = (change: Partial<QuietHours>) =>
    save({
      quiet_hours: {
        ...quietHours,
        ...change,
        time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      },
    });

  return (
    <>
      <SettingsCard title="Pause">
        <SettingSelect
          id={`${id}-pause`}
          label="Pause popups"
          description="Notifications still reach your bell."
          value={pause.value}
          valueLabel={pause.label}
          options={PAUSES.map((value) => ({ value, label: PAUSE_LABELS[value] }))}
          onChange={(value) => save({ pause: value })}
        />
      </SettingsCard>
      <SettingsCard title="Every day">
        <SettingSwitch
          id={`${id}-quiet`}
          label="Quiet hours"
          description="No popups between these times."
          isOn={quietHours.is_on}
          onChange={(isOn) => saveQuietHours({ is_on: isOn })}
        />
        {quietHours.is_on && (
          // A failed save starts the fields over with the saved times.
          <QuietHoursFields
            key={failures}
            start={quietHours.start}
            end={quietHours.end}
            onChange={saveQuietHours}
          />
        )}
      </SettingsCard>
    </>
  );
}
