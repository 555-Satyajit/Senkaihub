import { apiClient } from "@/lib/api/client";
import { ApiRequestError } from "@/lib/api/errors";
import type {
  ChatMessage,
  ChatMessagePage,
  ChatReportReason,
  ChatRoom,
  ChatRoomInput,
  ChatRooms,
  MuteHours,
} from "../model/clan";
import type { PageRequest } from "../model/room-sync";

/** Without an answer by then, the message counts as not sent and can be tried again. */
const SEND_TIMEOUT_MS = 15_000;
const PAGE_SIZE = 50;

export async function fetchChatRooms(slug: string): Promise<ChatRooms> {
  const { data, error, response } = await apiClient.GET("/api/chat/clans/{slug}/rooms", {
    params: { path: { slug } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function createChatRoom(slug: string, input: ChatRoomInput): Promise<ChatRoom> {
  const { data, error, response } = await apiClient.POST("/api/chat/clans/{slug}/rooms", {
    params: { path: { slug } },
    body: input,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function updateChatRoom(
  roomId: number,
  input: Partial<ChatRoomInput>,
): Promise<ChatRoom> {
  const { data, error, response } = await apiClient.PATCH("/api/chat/rooms/{room_id}", {
    params: { path: { room_id: roomId } },
    body: input,
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function archiveChatRoom(roomId: number): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/chat/rooms/{room_id}", {
    params: { path: { room_id: roomId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function fetchChatMessages(
  roomId: number,
  page: PageRequest,
): Promise<ChatMessagePage> {
  const { data, error, response } = await apiClient.GET("/api/chat/rooms/{room_id}/messages", {
    params: { path: { room_id: roomId }, query: { ...page, limit: PAGE_SIZE } },
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

/** Sending the same `clientId` again gives back the message that is already there. */
export async function sendChatMessage(
  roomId: number,
  message: { body: string; clientId: string; replyTo: number | null },
): Promise<ChatMessage> {
  const { data, error, response } = await apiClient.POST("/api/chat/rooms/{room_id}/messages", {
    params: { path: { room_id: roomId } },
    body: { body: message.body, client_id: message.clientId, reply_to: message.replyTo },
    signal: AbortSignal.timeout(SEND_TIMEOUT_MS),
  });
  if (error) throw new ApiRequestError(response.status, error);
  return data;
}

export async function deleteChatMessage(messageId: number): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/chat/messages/{message_id}", {
    params: { path: { message_id: messageId } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function markChatRead(roomId: number, messageId: number): Promise<void> {
  const { error, response } = await apiClient.POST("/api/chat/rooms/{room_id}/read", {
    params: { path: { room_id: roomId } },
    body: { message_id: messageId },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function reportChatMessage(
  messageId: number,
  reason: ChatReportReason,
): Promise<void> {
  const { error, response } = await apiClient.POST("/api/chat/messages/{message_id}/report", {
    params: { path: { message_id: messageId } },
    body: { reason },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function muteClanMember(
  slug: string,
  username: string,
  hours: MuteHours,
): Promise<void> {
  const { error, response } = await apiClient.PUT("/api/chat/clans/{slug}/mutes/{username}", {
    params: { path: { slug, username } },
    body: { hours },
  });
  if (error) throw new ApiRequestError(response.status, error);
}

export async function unmuteClanMember(slug: string, username: string): Promise<void> {
  const { error, response } = await apiClient.DELETE("/api/chat/clans/{slug}/mutes/{username}", {
    params: { path: { slug, username } },
  });
  if (error) throw new ApiRequestError(response.status, error);
}
