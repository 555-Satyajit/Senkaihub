"use client";

import { createContext, useContext, useEffect, useEffectEvent, useSyncExternalStore } from "react";
import type { RealtimeConnection, RealtimeEvents, RealtimeEventType } from "../model/events";
import type { RealtimeClient } from "../model/realtime-client";

/** Null outside the provider, e.g. in a test of one screen: then nothing arrives. */
export const RealtimeContext = createContext<RealtimeClient | null>(null);

/** Calls `handler` for each event of this type while the component is mounted. */
export function useRealtimeEvent<Type extends RealtimeEventType>(
  type: Type,
  handler: (data: RealtimeEvents[Type]) => void,
) {
  const client = useContext(RealtimeContext);
  const onEvent = useEffectEvent(handler);
  useEffect(() => client?.on(type, (data) => onEvent(data)), [client, type]);
}

/** Calls `handler` each time the stream opened. Whatever happened before that was missed. */
export function useRealtimeCatchUp(handler: (info: { isFirst: boolean }) => void) {
  const client = useContext(RealtimeContext);
  const onCatchUp = useEffectEvent(handler);
  useEffect(() => client?.onCatchUp((info) => onCatchUp(info)), [client]);
}

const noSubscription = () => () => {};
const live = () => "live" as const;

/** Whether events arrive by themselves. When not `live`, ask the server now and then. */
export function useRealtimeConnection(): RealtimeConnection {
  const client = useContext(RealtimeContext);
  return useSyncExternalStore(
    client?.subscribe ?? noSubscription,
    client?.getConnection ?? live,
    live,
  );
}
