import { API_BASE_URL } from "@/lib/api/client";
import { REALTIME_EVENT_TYPES } from "../model/events";
import type { StreamCallbacks } from "../model/realtime-client";

/** Opens the event stream. The returned function closes it, after which nothing is called. */
export function openEventStream({ onOpen, onEvent, onClose }: StreamCallbacks): () => void {
  const source = new EventSource(`${API_BASE_URL}/api/realtime/stream`, { withCredentials: true });
  source.onopen = onOpen;
  // EventSource would reconnect by itself, at once and without saying why it failed. Closing it on
  // every error leaves the waiting and the session check to us.
  source.onerror = () => {
    source.close();
    onClose();
  };
  for (const type of REALTIME_EVENT_TYPES) {
    source.addEventListener(type, (event: MessageEvent<string>) =>
      onEvent(type, JSON.parse(event.data)),
    );
  }
  return () => source.close();
}
