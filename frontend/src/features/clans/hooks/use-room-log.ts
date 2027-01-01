"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import { useRealtimeConnection } from "@/features/realtime";
import { ApiRequestError } from "@/lib/api/errors";
import { deleteChatMessage, fetchChatMessages, sendChatMessage } from "../api/clan-chat-api";
import type { ChatQuote } from "../model/clan";
import { clanErrorMessage } from "../model/clan-errors";
import {
  addOutgoing,
  CLOSED_LOG,
  deleteMessage,
  dropOutgoing,
  EMPTY_LOG,
  oldestId,
  receiveMessages,
  receiveOlderPage,
  setOutgoingError,
  trimMessages,
  type OutgoingMessage,
  type RoomLog,
} from "../model/message-list";
import { syncRoom } from "../model/room-sync";
import { clanKeys } from "./clan-keys";
import { CHAT_POLL_MS } from "./use-chat-rooms";
import { retryClanQuery } from "./use-clans";

/** Above this, the oldest messages are let go of while the reader is at the newest ones. */
const TRIM_ABOVE = 300;
const TRIM_TO = 200;

/** No answer came, so the message may or may not have arrived. Trying again is safe. */
const sendError = (error: unknown) =>
  error instanceof ApiRequestError ? clanErrorMessage(error) : "No answer from the server.";

/** One room's messages, and everything the viewer does with them. */
export function useRoomLog(slug: string, roomId: number) {
  const queryClient = useQueryClient();
  const connection = useRealtimeConnection();
  const { user } = useCurrentUser();
  const username = user?.username ?? "";
  const queryKey = clanKeys.chatRoomLog(slug, username, roomId);
  const roomsKey = clanKeys.chatRooms(slug, username);

  const update = (change: (log: RoomLog) => RoomLog) =>
    queryClient.setQueryData<RoomLog>(queryKey, (log) => log && change(log));
  const refreshRooms = () => void queryClient.invalidateQueries({ queryKey: roomsKey });

  const query = useQuery({
    queryKey,
    queryFn: async () => {
      try {
        return await syncRoom(
          () => queryClient.getQueryData<RoomLog>(queryKey),
          (page) => fetchChatMessages(roomId, page),
        );
      } catch (error) {
        if (!(error instanceof ApiRequestError && error.status === 404)) throw error;
        refreshRooms();
        return CLOSED_LOG;
      }
    },
    staleTime: 0, // opening a room always catches up
    refetchOnWindowFocus: true,
    refetchInterval: connection === "live" ? false : CHAT_POLL_MS,
    retry: retryClanQuery,
  });
  const log = query.data ?? EMPTY_LOG;

  const older = useMutation({
    mutationFn: async () => {
      const before = oldestId(log);
      if (before === null) return;
      const page = await fetchChatMessages(roomId, { before });
      update((current) => receiveOlderPage(current, before, page));
    },
  });

  const deliver = async (message: OutgoingMessage) => {
    try {
      const sent = await sendChatMessage(roomId, {
        body: message.body,
        clientId: message.clientId,
        replyTo: message.replyTo?.id ?? null,
      });
      update((current) => receiveMessages(current, [sent]));
    } catch (error) {
      update((current) => setOutgoingError(current, message.clientId, sendError(error)));
      // Muted, suspended or shut out: the page doesn't know yet.
      if (error instanceof ApiRequestError && [403, 404].includes(error.status)) refreshRooms();
    }
  };

  return {
    log,
    isLoading: !log.isLoaded && !log.isClosed && !query.isError,
    /** The room couldn't be loaded at all. */
    error: log.isLoaded || log.isClosed ? null : query.error,
    reload: () => void query.refetch(),
    isLoadingOlder: older.isPending,
    isOlderError: older.isError,
    loadOlder: () => {
      if (log.hasOlder && !older.isPending) older.mutate();
    },
    /** Shown at once. It gets the server's id and time when that answers. */
    send: (body: string, replyTo: ChatQuote | null) => {
      if (!user) return;
      const message: OutgoingMessage = {
        clientId: crypto.randomUUID(),
        author: {
          username,
          display_name: "", // the server's copy brings it
          avatar_url: user.avatar_url,
        },
        body,
        replyTo,
        createdAt: new Date().toISOString(),
        error: null,
      };
      update((current) => addOutgoing(current, message));
      void deliver(message);
    },
    retry: (message: OutgoingMessage) => {
      update((current) => setOutgoingError(current, message.clientId, null));
      void deliver(message);
    },
    discard: (clientId: string) => update((current) => dropOutgoing(current, clientId)),
    remove: async (messageId: number) => {
      await deleteChatMessage(messageId);
      update((current) => deleteMessage(current, messageId));
    },
    /** For when the reader is at the newest message. */
    trim: () => {
      if (log.messages.length > TRIM_ABOVE) update((current) => trimMessages(current, TRIM_TO));
    },
  };
}
