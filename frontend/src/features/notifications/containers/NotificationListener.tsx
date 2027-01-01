"use client";

import { Suspense } from "react";
import { useNotificationEvents, useOpenedNotification } from "../hooks/use-notifications";
import { usePushDeviceSync } from "../hooks/use-push-device";

/** Keeps the unread count and this device's popups current on every page. Shows nothing itself. */
export function NotificationListener() {
  useNotificationEvents();
  usePushDeviceSync();
  return (
    // Reading the address would otherwise keep every page from being rendered on the server.
    <Suspense fallback={null}>
      <OpenedFromPopup />
    </Suspense>
  );
}

function OpenedFromPopup() {
  useOpenedNotification();
  return null;
}
