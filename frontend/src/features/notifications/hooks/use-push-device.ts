"use client";

import { useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { useFeatureFlag } from "@/features/flags/hooks/useFeatureFlags";
import {
  dropOthersSubscription,
  dropSubscriptionAfterSession,
  isInstalledApp,
  isPushSupported,
  ownSubscription,
  pushKeys,
  subscribeThisBrowser,
  unsubscribeThisBrowser,
} from "@/lib/push/this-browser";
import { fetchPushConfig, removePushDevice, savePushDevice } from "../api/push-api";
import { isAppleMobile, pushState, type PushState } from "../model/push-state";

const pushConfigKey = ["push-config"] as const;
const pushDeviceKey = (userId: number | undefined) => ["push-device", userId] as const;

/** Who is asking, and the server's key; no key while push is off or the server has none. */
function usePushServer() {
  const { user } = useCurrentUser();
  const hasNotifications = useFeatureFlag("notifications");
  const hasPush = useFeatureFlag("notifications.push");
  const isOn = hasNotifications && hasPush;
  const { data } = useQuery({
    queryKey: pushConfigKey,
    queryFn: fetchPushConfig,
    enabled: isOn && Boolean(user),
  });
  return { userId: user?.id, publicKey: isOn && data?.is_available ? data.public_key : "" };
}

async function readState(userId: number, publicKey: string): Promise<PushState> {
  const isSupported = isPushSupported();
  return pushState({
    needsInstall: isAppleMobile(navigator) && !isInstalledApp(),
    isSupported,
    permission: isSupported ? Notification.permission : "default",
    isSubscribed: isSupported && (await ownSubscription(userId, publicKey)) !== null,
  });
}

/** The state of this device and the switch for it. The state is null while there is none to show. */
export function usePushDevice() {
  const queryClient = useQueryClient();
  const { userId, publicKey } = usePushServer();
  const query = useQuery({
    queryKey: pushDeviceKey(userId),
    queryFn: () => readState(userId ?? 0, publicKey),
    enabled: userId !== undefined && publicKey !== "",
    staleTime: 0,
    refetchOnWindowFocus: true, // they may have changed the permission meanwhile
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: pushDeviceKey(userId) });

  const turnOn = useMutation({
    mutationFn: async (answer: Promise<NotificationPermission>) => {
      if ((await answer) !== "granted" || userId === undefined) return;
      const subscription = await subscribeThisBrowser(userId, publicKey);
      try {
        await savePushDevice(pushKeys(subscription));
      } catch (error) {
        // Nothing would arrive, so don't look as if it were on.
        await unsubscribeThisBrowser();
        throw error;
      }
    },
    onSettled: refresh,
  });

  const turnOff = useMutation({
    mutationFn: async () => {
      if (userId === undefined) return;
      const subscription = await ownSubscription(userId, publicKey);
      if (!subscription) return;
      // Either one alone stops the popups, so only both failing is a failure.
      const results = await Promise.allSettled([
        unsubscribeThisBrowser(),
        removePushDevice(subscription.endpoint),
      ]);
      if (results.every((result) => result.status === "rejected")) {
        throw new Error("This device could not be turned off");
      }
    },
    onSettled: refresh,
  });

  return {
    state: publicKey ? (query.data ?? null) : null,
    isBusy: turnOn.isPending || turnOff.isPending,
    /** Call it from a click: browsers only show the permission question then. */
    turnOn: (onError: () => void) => turnOn.mutate(Notification.requestPermission(), { onError }),
    turnOff: (onError: () => void) => turnOff.mutate(undefined, { onError }),
  };
}

/** On load: saves this person's subscription again, and ends one whose owner isn't signed in. */
export function usePushDeviceSync() {
  const { userId, publicKey } = usePushServer();
  const { user, isLoading, isError } = useCurrentUser();
  // Only when the server said so: a request that failed says nothing about the session.
  const isSignedOut = !user && !isLoading && !isError;

  useEffect(() => {
    if (isSignedOut) dropSubscriptionAfterSession().catch(() => undefined);
  }, [isSignedOut]);

  useEffect(() => {
    if (userId === undefined) return;
    const sync = async () => {
      await dropOthersSubscription(userId);
      const own = publicKey ? await ownSubscription(userId, publicKey) : null;
      if (own) await savePushDevice(pushKeys(own));
    };
    // The next page load tries again, and without it the last saved address still holds.
    sync().catch(() => undefined);
  }, [userId, publicKey]);
}
