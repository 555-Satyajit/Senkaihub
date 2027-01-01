"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useCurrentUser, useSessionCheck } from "@/features/auth";
import { openEventStream } from "../api/event-stream";
import { RealtimeContext } from "../hooks/use-realtime";
import { RealtimeClient } from "../model/realtime-client";

/**
 * The tab's one event stream. It lives in the root layout, so changing pages keeps it open, and is
 * only there for somebody who is signed in and has finished onboarding.
 */
export function RealtimeProvider({ children }: { children: ReactNode }) {
  const { user } = useCurrentUser();
  const checkSession = useSessionCheck();
  const [client] = useState(
    () => new RealtimeClient({ openStream: openEventStream, checkSession }),
  );
  const username = user && !user.needs_onboarding ? user.username : null;

  useEffect(() => {
    if (!username) return;
    client.start(username);
    const onVisibility = () => {
      if (document.visibilityState === "visible") client.handleVisible();
    };
    const onOnline = () => client.handleOnline();
    const onOffline = () => client.handleOffline();
    document.addEventListener("visibilitychange", onVisibility);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      client.stop();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, [client, username]);

  return <RealtimeContext value={client}>{children}</RealtimeContext>;
}
