"use client";

import { useId } from "react";
import { SettingSelect } from "@/components/settings/setting-select";
import { SettingsCard } from "@/components/settings/settings-card";
import { SettingsSkeleton } from "@/components/settings/settings-skeleton";
import { NotificationMessage } from "../components/NotificationMessage";
import { showSaveError } from "../components/save-error";
import {
  useNotificationSettings,
  useSaveNotificationSettings,
} from "../hooks/use-notification-settings";
import { CHOICE_LABELS, GROUP_CARDS, GROUP_TEXT } from "../model/notification-settings";

/** "What you get" on the settings page: a choice for each group. */
export function NotificationGroupsContainer() {
  const id = useId();
  const { settings, isError, retry } = useNotificationSettings();
  const save = useSaveNotificationSettings(showSaveError);

  if (isError) {
    return <NotificationMessage title="We couldn't load your settings" onRetry={retry} />;
  }
  if (!settings) return <SettingsSkeleton />;

  return GROUP_CARDS.map((card) => (
    <SettingsCard key={card.title} title={card.title}>
      {settings.groups
        .filter((row) => card.groups.includes(row.group))
        .map(({ group, choice, choices }) => (
          <SettingSelect
            key={group}
            id={`${id}-${group}`}
            {...GROUP_TEXT[group]}
            value={choice}
            valueLabel={CHOICE_LABELS[choice]}
            options={choices.map((value) => ({ value, label: CHOICE_LABELS[value] }))}
            onChange={(value) => save({ groups: { [group]: value } })}
          />
        ))}
    </SettingsCard>
  ));
}
