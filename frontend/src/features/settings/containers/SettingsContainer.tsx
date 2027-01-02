"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { LogOut } from "lucide-react";
import { SettingsSkeleton } from "@/components/settings/settings-skeleton";
import { Button } from "@/components/ui/button";
import { toast } from "@/components/ui/toast";
import { LOGIN_PATH, loginPath, useCurrentUser, useLogout } from "@/features/auth";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import { NotificationMessage, usePushAvailability } from "@/features/notifications";
import { SettingsPanes } from "./SettingsPanes";
import { settingsGroups } from "./settings-sections";

/** The settings page of whoever is signed in. */
export function SettingsContainer() {
  const router = useRouter();
  const linked = useSearchParams().get("section");
  const { user, isLoading, isError, refetch } = useCurrentUser();
  const hasNotifications = useFeatureFlag("notifications");
  const push = usePushAvailability();
  // Here and not in a row: the rows are gone once the person is, and with them what comes next.
  const logout = useLogout();

  const isLeaving = !user && (logout.isPending || logout.isSuccess);
  if (isLoading || isLeaving) {
    return (
      <div className="mx-auto w-full max-w-4xl pt-1">
        <SettingsSkeleton />
      </div>
    );
  }
  if (!user && isError) {
    return <NotificationMessage title="We couldn't load your account" onRetry={() => void refetch()} />;
  }
  if (!user) {
    return (
      <NotificationMessage
        title="Log in to see your settings."
        action={
          <Button nativeButton={false} render={<Link href={loginPath("/settings")} />}>
            Log in
          </Button>
        }
      />
    );
  }

  const logOut = () =>
    logout.mutate(undefined, {
      onSuccess: () => router.replace(LOGIN_PATH),
      onError: () => toast.add({ type: "error", title: "We couldn't log you out. Try again." }),
    });
  const groups = [
    // The popup group appears once the server has said that it sends any.
    ...settingsGroups({ notifications: hasNotifications, popups: push.isAvailable }),
    {
      title: "Log out",
      items: [
        {
          onSelect: logOut,
          isBusy: logout.isPending,
          label: "Log out",
          description: "On this device",
          icon: LogOut,
        },
      ],
    },
  ];
  return (
    <SettingsPanes
      key={linked}
      groups={groups}
      first={hasNotifications ? "groups" : "account"}
      linked={linked}
    />
  );
}
