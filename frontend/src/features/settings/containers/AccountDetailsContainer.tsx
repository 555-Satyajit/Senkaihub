"use client";

import { SettingValue, SettingsCard } from "@/components/settings/settings-card";
import { useCurrentUser } from "@/features/auth";

/** "Account details" on the settings page. Nothing here can be changed. */
export function AccountDetailsContainer() {
  const { user } = useCurrentUser();
  if (!user) return null; // the settings page asks for a login

  return (
    <SettingsCard title="Sign-in">
      <dl className="divide-y divide-border/40">
        <SettingValue label="Google email" value={user.email} />
        <SettingValue label="Username" value={`@${user.username}`} />
      </dl>
    </SettingsCard>
  );
}
