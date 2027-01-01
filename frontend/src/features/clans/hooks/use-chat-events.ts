"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { useRealtimeCatchUp, useRealtimeEvent } from "@/features/realtime";
import { useCoalesced } from "@/hooks/use-coalesced";
import type { ChatRooms } from "../model/clan";
import { deleteMessage, EMPTY_LOG, receiveMessages, type RoomLog } from "../model/message-list";
import { withDeletedMessage, withNewMessage } from "../model/room-list";
import { clanKeys } from "./clan-keys";

const REFRESH_AFTER_MS = 500;

/** Puts what the stream brings into the clan's rooms, while its chat is open. */
export function useChatEvents(slug: string) {
  const queryClient = useQueryClient();
  const { user } = useCurrentUser();
  const username = user?.username ?? "";
  const roomsKey = clanKeys.chatRooms(slug, username);
  const refreshRooms = useCoalesced(
    () => void queryClient.invalidateQueries({ queryKey: roomsKey }),
    REFRESH_AFTER_MS,
  );

  /** A room that is still loading keeps the event too: its page may be from before it. */
  const updateLog = (roomId: number, change: (log: RoomLog) => RoomLog) => {
    const queryKey = clanKeys.chatRoomLog(slug, username, roomId);
    const state = queryClient.getQueryState<RoomLog>(queryKey);
    if (!state || (!state.data?.isLoaded && state.fetchStatus === "idle")) return;
    queryClient.setQueryData<RoomLog>(queryKey, (log) => change(log ?? EMPTY_LOG));
  };

  useRealtimeEvent("chat.message", (message) => {
    const known = queryClient.getQueryData<ChatRooms>(roomsKey);
    if (!known?.rooms.some((room) => room.id === message.room_id)) {
      refreshRooms(); // a room made or opened to the viewer since
      return;
    }
    updateLog(message.room_id, (log) => receiveMessages(log, [message]));
    queryClient.setQueryData(roomsKey, withNewMessage(known, message, username));
    // An answer under way may be from before this message.
    if (queryClient.isFetching({ queryKey: roomsKey })) refreshRooms();
  });

  useRealtimeEvent("chat.deleted", ({ id, room_id }) => {
    updateLog(room_id, (log) => deleteMessage(log, id));
    queryClient.setQueryData<ChatRooms>(roomsKey, (known) => known && withDeletedMessage(known, id));
  });

  useRealtimeCatchUp(async () => {
    refreshRooms();
    const queryKey = clanKeys.chatMessages(slug, username);
    // A first load under way can't be started over, and may have been answered before the stream
    // opened. Wait for it, then ask again.
    await queryClient.refetchQueries(
      { queryKey, type: "active", predicate: (query) => !query.state.data },
      { cancelRefetch: false },
    );
    await queryClient.invalidateQueries({ queryKey });
  });
}
