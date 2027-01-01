"use client";

import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { useRoomLog } from "../hooks/use-room-log";
import type { ChatRoom, ClanDetails } from "../model/clan";
import { clanErrorMessage } from "../model/clan-errors";
import { ChatConversationContainer } from "./ChatConversationContainer";

interface ChatRoomContainerProps {
  clan: ClanDetails;
  room: ChatRoom;
  mutedUntil: string | null;
}

/** Loads one room. Give it the room's id as its `key`. */
export function ChatRoomContainer({ clan, room, mutedUntil }: ChatRoomContainerProps) {
  const chat = useRoomLog(clan.slug, room.id);
  if (chat.isLoading) return <ClanListSkeleton label="Loading messages" />;
  if (chat.error) {
    return (
      <ClanMessage
        title="We couldn't load this room"
        text={clanErrorMessage(chat.error)}
        onRetry={chat.reload}
      />
    );
  }
  // The list of rooms is being asked again, and will say why.
  if (chat.log.isClosed) return <ClanListSkeleton label="Checking the room" />;
  return <ChatConversationContainer clan={clan} room={room} mutedUntil={mutedUntil} chat={chat} />;
}
