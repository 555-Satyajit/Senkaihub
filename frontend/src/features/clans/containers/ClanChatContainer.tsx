"use client";

import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useRealtimeConnection } from "@/features/realtime";
import { ChatRoomHeader } from "../components/ChatRoomHeader";
import { ChatRoomList } from "../components/ChatRoomList";
import { ChatRoomPanel } from "../components/ChatRoomPanel";
import { ClanListSkeleton } from "../components/ClanListSkeleton";
import { ClanMessage } from "../components/ClanMessage";
import { useChatEvents } from "../hooks/use-chat-events";
import { useChatRooms } from "../hooks/use-chat-rooms";
import { useClanMembers } from "../hooks/use-clans";
import { useMuteEnd } from "../hooks/use-mute-end";
import type { ChatRoom, ClanDetails } from "../model/clan";
import { clanErrorCode, clanErrorMessage } from "../model/clan-errors";
import { parseRoomId, roomAudience, roomHref } from "../model/room-list";
import { ChatRoomContainer } from "./ChatRoomContainer";
import { ChatRoomSettingsContainer, type RoomBeingEdited } from "./ChatRoomSettingsContainer";

/**
 * The clan's chat, for its members. Which room is open is in the address. Without one, the main
 * room shows next to the list, and a phone shows only the list.
 */
export function ClanChatContainer({ clan }: { clan: ClanDetails }) {
  const roomId = parseRoomId(useSearchParams().get("room"));
  const rooms = useChatRooms(clan);
  const members = useClanMembers(clan.slug);
  const connection = useRealtimeConnection();
  const [editing, setEditing] = useState<RoomBeingEdited>(null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const hasChosen = useRef(false);
  useChatEvents(clan.slug);
  useMuteEnd(rooms.data?.muted_until ?? null, () => void rooms.refetch());

  const open = (room: ChatRoom | null) => {
    hasChosen.current = room !== null;
    const href = roomHref(clan.slug, room);
    // From the list, so that going back returns to it. Between rooms it would only pile up.
    if (room && roomId === null) window.history.pushState(null, "", href);
    else window.history.replaceState(null, "", href);
  };
  // The button that opened the room is covered on a phone.
  useEffect(() => {
    if (roomId !== null && hasChosen.current) headingRef.current?.focus();
  }, [roomId]);

  const isGone = clanErrorCode(rooms.error) === "room_not_found";
  if (isGone) {
    return (
      <ClanMessage title="This chat closed" text={`You're no longer in ${clan.name}.`} />
    );
  }
  if (rooms.isPending) return <ClanListSkeleton label="Loading rooms" />;
  if (!rooms.data) {
    return (
      <ClanMessage
        title="We couldn't load the chat"
        text={clanErrorMessage(rooms.error)}
        onRetry={() => void rooms.refetch()}
      />
    );
  }

  const all = rooms.data.rooms;
  const active = roomId === null ? all[0] : all.find(({ id }) => id === roomId);
  const canManage = clan.viewer.permissions.includes("manage_rooms") && !clan.is_suspended;
  return (
    <div className="-mx-3 -mt-4 flex min-h-0 flex-1 overflow-hidden bg-background sm:mx-0 sm:mt-0 sm:rounded-2xl sm:border sm:border-border/50 md:h-[calc(100dvh-11rem)] md:min-h-[520px]">
      <div
        className={`flex min-h-0 min-w-0 flex-1 flex-col bg-background md:w-[320px] md:flex-none md:border-r md:border-border/50 lg:w-[360px] ${
          roomId === null ? "" : "max-md:hidden"
        }`}
      >
        <ChatRoomList
          rooms={all}
          members={members.data ?? []}
          activeId={active?.id ?? null}
          titles={clan.role_titles}
          onSelect={open}
          action={
            canManage && (
              <Button
                type="button"
                variant="default"
                size="icon"
                aria-label="New room"
                title="New room"
                onClick={() => setEditing("new")}
                style={{ background: "var(--gradient-btn)" }}
                className="size-9 rounded-full border-0 text-primary-foreground shadow-sm shadow-primary/25 transition-transform active:scale-95"
              >
                <Plus aria-hidden="true" className="size-4" />
              </Button>
            )
          }
        />
      </div>

      <ChatRoomPanel isOpenOnPhone={roomId !== null}>
        {active ? (
          <>
            <ChatRoomHeader
              room={active}
              audience={roomAudience(active.min_role, clan.role_titles)}
              connection={connection}
              headingRef={headingRef}
              onBack={() => open(null)}
              onSettings={canManage ? () => setEditing(active) : undefined}
            />
            <ChatRoomContainer
              key={active.id}
              clan={clan}
              room={active}
              mutedUntil={rooms.data.muted_until}
            />
          </>
        ) : (
          <div role="status" className="flex flex-1 items-center justify-center p-4">
            <ClanMessage
              title="This room closed"
              text="It was closed, or your role doesn't open it any more."
              action={
                <Button type="button" variant="outline" onClick={() => open(null)}>
                  Back to the rooms
                </Button>
              }
            />
          </div>
        )}
      </ChatRoomPanel>

      <ChatRoomSettingsContainer
        clan={clan}
        editing={editing}
        onClose={() => setEditing(null)}
        onCreated={open}
        onArchived={() => open(null)}
      />
    </div>
  );
}
