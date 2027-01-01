import type { ReactNode } from "react";
import { Hash, Lock } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { ChatRoom, RoleTitles } from "../model/clan";
import { displayName } from "../model/clan-labels";
import { roomAudience, unreadLabel } from "../model/room-list";

interface ChatRoomListProps {
  rooms: ChatRoom[];
  /** The one shown next to the list. */
  activeId: number | null;
  titles: RoleTitles;
  onSelect: (room: ChatRoom) => void;
  action?: ReactNode;
}

function lastLine({ last_message: last, description }: ChatRoom): string {
  if (!last) return description || "No messages yet";
  return `${displayName(last.author)}: ${last.deleted ? "message deleted" : last.body}`;
}

/** The rooms somebody can open, with what they haven't read. */
export function ChatRoomList({ rooms, activeId, titles, onSelect, action }: ChatRoomListProps) {
  return (
    <section aria-labelledby="chat-rooms" className="flex min-h-0 min-w-0 flex-1 flex-col gap-3">
      <div className="flex min-h-8 items-center justify-between gap-2">
        <h2 id="chat-rooms" className="font-heading text-sm font-bold text-foreground">
          Rooms
        </h2>
        {action}
      </div>
      <ul className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto">
        {rooms.map((room) => {
          const isActive = room.id === activeId;
          const audience = roomAudience(room.min_role, titles);
          const Icon = audience ? Lock : Hash;
          return (
            <li key={room.id}>
              <Button
                type="button"
                variant="ghost"
                aria-current={isActive ? "true" : undefined}
                onClick={() => onSelect(room)}
                className={`h-auto w-full justify-start gap-3 px-3 py-2.5 text-left ${
                  isActive ? "md:bg-secondary" : ""
                }`}
              >
                <Icon aria-hidden="true" className="text-muted-foreground" />
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className="truncate font-semibold text-foreground">
                    {room.name}
                    {audience && <span className="sr-only"> ({audience})</span>}
                  </span>
                  <span className="truncate text-xs font-normal text-muted-foreground">
                    {lastLine(room)}
                  </span>
                </span>
                {room.unread_count > 0 && (
                  <Badge>
                    {unreadLabel(room.unread_count)}
                    <span className="sr-only"> unread</span>
                  </Badge>
                )}
              </Button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
