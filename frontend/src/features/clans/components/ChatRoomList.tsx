"use client";

import { useState, type ReactNode } from "react";
import { Hash, Lock, Search } from "lucide-react";
import {
  Avatar,
  AvatarFallback,
  AvatarGroup,
  AvatarGroupCount,
  AvatarImage,
} from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import type { ChatRoom, ClanMember, ClanRole, RoleTitles } from "../model/clan";
import { CLAN_ROLES, displayName } from "../model/clan-labels";
import { roomAudience, unreadLabel } from "../model/room-list";

interface ChatRoomListProps {
  rooms: ChatRoom[];
  members?: ClanMember[];
  /** The one shown next to the list. */
  activeId: number | null;
  titles: RoleTitles;
  onSelect: (room: ChatRoom) => void;
  action?: ReactNode;
}

const MAX_AVATARS = 3;

function roomSubtitle(room: ChatRoom, audience: string | null): string {
  if (room.description) return room.description;
  return audience ?? "All clan members";
}

function membersForRoom(members: ClanMember[], minRole: ClanRole | null): ClanMember[] {
  if (!minRole) return members;
  const maxIndex = CLAN_ROLES.indexOf(minRole);
  if (maxIndex === -1) return members;
  return members.filter((member) => {
    const idx = CLAN_ROLES.indexOf(member.role);
    return idx !== -1 && idx <= maxIndex;
  });
}

/** The rooms somebody can open, showing eligible member avatars instead of message text. */
export function ChatRoomList({
  rooms,
  members = [],
  activeId,
  titles,
  onSelect,
  action,
}: ChatRoomListProps) {
  const [query, setQuery] = useState("");
  const needle = query.trim().toLowerCase();
  const visible = needle
    ? rooms.filter((room) => {
        const audience = roomAudience(room.min_role, titles);
        return (
          room.name.toLowerCase().includes(needle) ||
          roomSubtitle(room, audience).toLowerCase().includes(needle)
        );
      })
    : rooms;

  return (
    <section aria-labelledby="chat-rooms" className="flex min-h-0 min-w-0 flex-1 flex-col">
      <div className="sticky top-0 z-20 flex flex-col gap-3 border-b border-border/40 bg-background/95 px-4 pt-3.5 pb-3 backdrop-blur-md sm:px-5">
        <div className="flex items-center justify-between gap-2">
          <h2 id="chat-rooms" className="font-heading text-xl font-black tracking-tight text-foreground">
            Rooms
          </h2>
          {action}
        </div>
        <div className="relative">
          <Input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search rooms"
            aria-label="Search rooms"
            className="h-10 rounded-[12px] border-border/50 bg-secondary/50 pr-10 pl-3.5 text-sm hover:bg-secondary/70 focus-visible:bg-secondary"
          />
          <Search
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 right-3.5 size-4 -translate-y-1/2 text-muted-foreground"
          />
        </div>
      </div>

      <ul className="custom-scrollbar scroll-fade-b flex min-h-0 flex-1 flex-col gap-2 overflow-y-auto overscroll-contain p-3 pb-16 sm:p-4 md:pb-6">
        {visible.length === 0 && (
          <li className="py-8 text-center text-sm text-muted-foreground">No matching rooms</li>
        )}
        {visible.map((room) => {
          const isActive = room.id === activeId;
          const audience = roomAudience(room.min_role, titles);
          const Icon = audience ? Lock : Hash;
          const eligible = membersForRoom(members, room.min_role);
          const shown = eligible.slice(0, MAX_AVATARS);
          const extra = eligible.length - shown.length;
          return (
            <li key={room.id}>
              <button
                type="button"
                aria-current={isActive ? "true" : undefined}
                onClick={() => onSelect(room)}
                className={`group flex min-h-[58px] w-full cursor-pointer items-center gap-3 rounded-[14px] border p-3 text-left transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring ${
                  isActive
                    ? "border-transparent bg-secondary/45 hover:border-border/40 hover:bg-secondary/70 md:border-border md:bg-secondary md:shadow-md"
                    : "border-transparent bg-secondary/45 hover:border-border/40 hover:bg-secondary/70"
                }`}
              >
                <span
                  aria-hidden="true"
                  className={`flex size-10 shrink-0 items-center justify-center rounded-[10px] border border-border/60 transition-transform group-hover:scale-105 ${
                    audience
                      ? "bg-accent/15 text-accent"
                      : isActive
                        ? "bg-muted text-muted-foreground md:bg-primary/15 md:text-primary"
                        : "bg-muted text-muted-foreground"
                  }`}
                >
                  <Icon className="size-4" />
                </span>
                <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className="truncate font-heading text-sm font-semibold text-foreground">
                    {room.name}
                    {audience && <span className="sr-only"> ({audience})</span>}
                  </span>
                  <span className="min-w-0 truncate text-xs text-muted-foreground">
                    {roomSubtitle(room, audience)}
                  </span>
                </span>
                <span className="flex shrink-0 items-center gap-2">
                  {shown.length > 0 && (
                    <AvatarGroup>
                      {shown.map((member) => {
                        const memberName = displayName(member);
                        return (
                          <Avatar key={member.username} size="sm" className="after:border-0">
                            <AvatarImage src={member.avatar_url} alt="" />
                            <AvatarFallback className="text-[10px] font-semibold">
                              {memberName.slice(0, 1).toUpperCase()}
                            </AvatarFallback>
                          </Avatar>
                        );
                      })}
                      {extra > 0 && (
                        <AvatarGroupCount className="size-6 text-[10px] font-semibold">
                          +{extra}
                        </AvatarGroupCount>
                      )}
                    </AvatarGroup>
                  )}
                  {room.unread_count > 0 && (
                    <Badge className="h-5 min-w-5 shrink-0 justify-center rounded-full bg-primary px-1.5 text-[11px] font-bold text-primary-foreground shadow-sm">
                      {unreadLabel(room.unread_count)}
                      <span className="sr-only"> unread</span>
                    </Badge>
                  )}
                </span>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
