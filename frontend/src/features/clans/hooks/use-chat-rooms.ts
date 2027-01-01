"use client";

import { useEffect } from "react";
import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { toast } from "@/components/ui/toast";
import { useCurrentUser } from "@/features/auth";
import { useRealtimeConnection } from "@/features/realtime";
import { ApiRequestError } from "@/lib/api/errors";
import {
  archiveChatRoom,
  createChatRoom,
  fetchChatRooms,
  markChatRead,
  muteClanMember,
  reportChatMessage,
  unmuteClanMember,
  updateChatRoom,
} from "../api/clan-chat-api";
import type { ChatReportReason, ChatRoomInput, ChatRooms, MuteHours } from "../model/clan";
import { clanKeys } from "./clan-keys";
import { useClanMutation } from "./use-clan-actions";
import { retryClanQuery } from "./use-clans";

/** How often to ask while events don't arrive by themselves. */
export const CHAT_POLL_MS = 15_000;
const READ_AFTER_MS = 600;

/** Forgets the messages of rooms the viewer may no longer open. */
function forgetClosedRooms(client: QueryClient, messagesKey: readonly unknown[], open: number[]) {
  client.removeQueries({
    queryKey: messagesKey,
    predicate: ({ queryKey }) => !open.includes(queryKey.at(-1) as number),
  });
}

/** The clan's rooms the viewer may open. For its members only. */
export function useChatRooms(clan: { slug: string; name: string }) {
  const queryClient = useQueryClient();
  const { user } = useCurrentUser();
  const username = user?.username ?? "";
  const connection = useRealtimeConnection();
  const queryKey = clanKeys.chatRooms(clan.slug, username);
  const messagesKey = clanKeys.chatMessages(clan.slug, username);
  return useQuery({
    queryKey,
    queryFn: async () => {
      try {
        const answer = await fetchChatRooms(clan.slug);
        forgetClosedRooms(queryClient, messagesKey, answer.rooms.map(({ id }) => id));
        return answer;
      } catch (error) {
        if (error instanceof ApiRequestError && error.status === 404) {
          forgetClosedRooms(queryClient, messagesKey, []);
          // It was open. Said here, because the page takes the chat away as soon as it knows.
          if (queryClient.getQueryData(queryKey)) {
            toast.add({
              id: `chat-closed-${clan.slug}`, // asked twice at once, still one message
              type: "info",
              title: "This chat closed",
              description: `You're no longer in ${clan.name}.`,
              timeout: 0,
            });
            void queryClient.invalidateQueries({ queryKey: clanKeys.detail(clan.slug) });
          }
        }
        throw error;
      }
    },
    enabled: Boolean(username),
    staleTime: 0,
    refetchOnWindowFocus: true,
    refetchInterval: connection === "live" ? false : CHAT_POLL_MS,
    retry: retryClanQuery,
  });
}

export const useCreateRoom = (slug: string) =>
  useClanMutation((input: ChatRoomInput) => createChatRoom(slug, input));
export const useUpdateRoom = () =>
  useClanMutation(({ id, input }: { id: number; input: Partial<ChatRoomInput> }) =>
    updateChatRoom(id, input),
  );
export const useArchiveRoom = () => useClanMutation((id: number) => archiveChatRoom(id));

/** `hours` null ends the mute. */
export const useMuteMember = (slug: string) =>
  useClanMutation(({ username, hours }: { username: string; hours: MuteHours | null }) =>
    hours ? muteClanMember(slug, username, hours) : unmuteClanMember(slug, username),
  );

/** Changes nothing on the page, so nothing is fetched again. */
export const useReportMessage = () =>
  useMutation({
    mutationFn: ({ id, reason }: { id: number; reason: ChatReportReason }) =>
      reportChatMessage(id, reason),
  });

interface ReadingState {
  slug: string;
  roomId: number;
  /** The newest message, while the viewer is looking at it. Otherwise null. */
  seenId: number | null;
  hasUnread: boolean;
}

/** Tells the server how far the viewer has read, shortly after they did. */
export function useMarkRoomRead({ slug, roomId, seenId, hasUnread }: ReadingState) {
  const queryClient = useQueryClient();
  const { user } = useCurrentUser();
  const username = user?.username ?? "";

  useEffect(() => {
    if (seenId === null || !hasUnread) return;
    const timer = setTimeout(async () => {
      try {
        await markChatRead(roomId, seenId);
      } catch {
        return; // it stays unread, and the next message tries again
      }
      queryClient.setQueryData<ChatRooms>(
        clanKeys.chatRooms(slug, username),
        (known) =>
          known && {
            ...known,
            rooms: known.rooms.map((room) =>
              room.id === roomId ? { ...room, unread_count: 0 } : room,
            ),
          },
      );
    }, READ_AFTER_MS);
    return () => clearTimeout(timer);
  }, [queryClient, slug, username, roomId, seenId, hasUnread]);
}
