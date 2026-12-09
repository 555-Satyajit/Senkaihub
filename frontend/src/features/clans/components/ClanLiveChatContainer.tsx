"use client";

import { useState, useRef, useEffect } from "react";
import { ArrowLeft, Lock, Search, Users } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ClanChatRoom, ChatMessage } from "../model/clan-detail-types";
import { CreateChatRoomDialog } from "./CreateChatRoomDialog";
import { ChatMessageBubble } from "@/features/chat/components/ChatMessageBubble";
import { ChatInput } from "@/features/chat/components/ChatInput";
import { useCurrentUser } from "@/features/auth";

interface ClanLiveChatContainerProps {
  clanId: string;
  initialRooms: ClanChatRoom[];
  userRole?: string;
  currentUsername?: string;
  onMobileChatOpen?: (isOpen: boolean) => void;
}

type NewRoomInput = Pick<ClanChatRoom, "name" | "description"> & {
  topic: string;
  isPrivate: boolean;
};

export function ClanLiveChatContainer({
  clanId,
  initialRooms,
  userRole = "Shadow Monarch (Leader)",
  currentUsername,
  onMobileChatOpen,
}: ClanLiveChatContainerProps) {
  const { user } = useCurrentUser();
  const resolvedUsername = currentUsername || user?.username || "Member";
  const [rooms, setRooms] = useState<ClanChatRoom[]>(initialRooms);
  const [activeRoomId, setActiveRoomId] = useState<string>(initialRooms[0]?.id || "");
  const [mobileView, setMobileView] = useState<"rooms" | "chat">("rooms");
  const [roomSearch, setRoomSearch] = useState("");
  const [messageInput, setMessageInput] = useState("");
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const activeRoom = rooms.find((r) => r.id === activeRoomId) || rooms[0];

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [activeRoom?.messages.length]);

  const handleRoomCreated = (input: NewRoomInput) => {
    const newRoom: ClanChatRoom = {
      ...input,
      id: `room-${Date.now()}`,
      clanId,
      createdByName: resolvedUsername,
      createdAt: new Date().toISOString(),
      activeMembersCount: 1,
      messages: [],
    };
    setRooms((prev) => [...prev, newRoom]);
    setActiveRoomId(newRoom.id);
    setMobileView("chat");
    onMobileChatOpen?.(true);
  };

  const handleSendMessage = (e?: React.FormEvent) => {
    e?.preventDefault();
    const text = messageInput.trim();
    if (!text || !activeRoom) return;

    const newMsg: ChatMessage = {
      id: `msg-${Date.now()}`,
      roomId: activeRoom.id,
      sender: {
        username: resolvedUsername,
        name: resolvedUsername,
        avatar: user?.avatar_url ?? "",
        role: userRole,
      },
      content: text,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    };

    setRooms((prev) =>
      prev.map((r) =>
        r.id === activeRoom.id ? { ...r, messages: [...r.messages, newMsg] } : r,
      ),
    );
    setMessageInput("");
  };

  return (
    <div className="flex flex-col md:flex-row w-full h-[calc(100dvh-2rem)] md:h-[calc(100vh-220px)]">
      {/* Left: Council Rooms List (full screen on mobile when mobileView === 'rooms') */}
      <aside
        className={`${
          mobileView === "rooms" ? "flex" : "hidden md:flex"
        } flex-col min-h-0 w-full md:w-72 md:border-r md:border-border/50 md:pr-4 shrink-0`}
      >
        <div className="flex items-center justify-between py-2 mb-2">
          <div>
            <h2 className="text-sm font-bold text-foreground">Council Rooms</h2>
            <p className="text-[11px] text-muted-foreground">Invite-only leadership meetings</p>
          </div>
          <CreateChatRoomDialog onRoomCreated={handleRoomCreated} />
        </div>

        <div className="relative mb-3">
          <Search className="w-4 h-4 text-muted-foreground absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <Input
            type="search"
            value={roomSearch}
            onChange={(e) => setRoomSearch(e.target.value)}
            placeholder="Search council rooms..."
            aria-label="Search council rooms"
            className="w-full h-auto pl-9 pr-3.5 py-2.5 rounded-2xl bg-secondary/50 border-border/50 text-sm"
          />
        </div>

        <div className="flex-1 overflow-y-auto min-h-0 pb-20 md:pb-0 flex flex-col gap-2">
          {rooms
            .filter(
              (r) =>
                !roomSearch.trim() ||
                r.name.toLowerCase().includes(roomSearch.toLowerCase()) ||
                r.topic?.toLowerCase().includes(roomSearch.toLowerCase()),
            )
            .map((room) => {
              const isActive = room.id === activeRoom?.id;
              return (
                <button
                  key={room.id}
                  type="button"
                  onClick={() => {
                    setActiveRoomId(room.id);
                    setMobileView("chat");
                    onMobileChatOpen?.(true);
                  }}
                  className={`w-full text-left px-4 py-3.5 rounded-2xl flex items-center justify-between gap-3 transition-colors cursor-pointer ${
                    isActive
                      ? "bg-primary/15 border border-primary/30 text-foreground"
                      : "bg-secondary/40 hover:bg-secondary/70 border border-transparent text-foreground"
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-10 h-10 rounded-full bg-secondary flex items-center justify-center shrink-0">
                      <Lock className={`w-4 h-4 ${isActive ? "text-primary" : "text-muted-foreground"}`} />
                    </div>
                    <div className="min-w-0">
                      <div className="text-sm font-semibold truncate">{room.name}</div>
                      <div className="text-xs text-muted-foreground truncate">{room.topic}</div>
                    </div>
                  </div>
                  <span className="min-w-[22px] h-[22px] px-1.5 rounded-full bg-primary/20 text-primary text-[11px] font-bold flex items-center justify-center shrink-0">
                    {room.messages.length}
                  </span>
                </button>
              );
            })}
        </div>
      </aside>

      {/* Right: Active Council Room Chat */}
      <div
        className={`${
          mobileView === "chat" ? "flex" : "hidden md:flex"
        } flex-1 flex-col min-w-0 min-h-0 md:pl-5`}
      >
        {activeRoom ? (
          <>
            {/* Room Header */}
            <div className="flex items-center justify-between py-2.5 border-b border-border/50 gap-3">
              <div className="flex items-center gap-2.5 min-w-0">
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  onClick={() => {
                    setMobileView("rooms");
                    onMobileChatOpen?.(false);
                  }}
                  className="md:hidden w-8 h-8 rounded-lg shrink-0"
                  aria-label="Back to Council Rooms"
                >
                  <ArrowLeft className="w-4 h-4" />
                </Button>
                <Lock className="w-4 h-4 text-primary shrink-0" />
                <div className="min-w-0">
                  <h3 className="text-sm font-bold text-foreground truncate">{activeRoom.name}</h3>
                  <p className="text-[11px] text-muted-foreground truncate">{activeRoom.topic}</p>
                </div>
              </div>
              <div className="flex items-center gap-1.5 text-xs text-muted-foreground shrink-0">
                <Users className="w-3.5 h-3.5" />
                <span>{activeRoom.activeMembersCount} invited</span>
              </div>
            </div>

            {/* Messages Stream using ChatMessageBubble */}
            <div className="flex-1 overflow-y-auto py-4 px-1 flex flex-col gap-2">
              {activeRoom.messages.map((msg, idx) => {
                const sender = msg.sender.name || msg.sender.username || "Member";
                const senderAvatar = msg.sender.avatar;
                const senderRole = msg.sender.role;
                const prev = idx > 0 ? activeRoom.messages[idx - 1] : null;
                const prevSender = prev
                  ? prev.sender.name || prev.sender.username || "Member"
                  : null;
                const isMe = sender === resolvedUsername;
                const isGrouped = prevSender === sender;
                return (
                  <div key={msg.id} className={`flex items-start gap-2.5 ${isMe ? "justify-end" : ""}`}>
                    {!isMe && !isGrouped && (
                      <Avatar className="w-8 h-8 rounded-full shrink-0 mt-1">
                        {senderAvatar && <AvatarImage src={senderAvatar} alt={sender} />}
                        <AvatarFallback className="text-[10px]">
                          {sender.slice(0, 2).toUpperCase()}
                        </AvatarFallback>
                      </Avatar>
                    )}
                    <div className={`flex flex-col flex-1 min-w-0 ${!isMe && isGrouped ? "pl-[42px]" : ""}`}>
                      {!isMe && !isGrouped && (
                        <div className="flex items-center gap-2 mb-1 px-1">
                          <span className="text-xs font-bold text-foreground">
                            {sender}
                          </span>
                          {senderRole && (
                            <span className="text-[10px] font-semibold text-primary">
                              {senderRole}
                            </span>
                          )}
                        </div>
                      )}
                      <ChatMessageBubble
                        message={{
                          id: msg.id,
                          senderId: sender,
                          text: msg.content,
                          timestamp: msg.timestamp,
                          isMe,
                        }}
                      />
                    </div>
                  </div>
                );
              })}
              <div ref={messagesEndRef} />
            </div>

            {/* Sticky ChatInput */}
            <ChatInput
              value={messageInput}
              onChange={setMessageInput}
              onSubmit={handleSendMessage}
              recipientName={`#${activeRoom.name}`}
            />
          </>
        ) : (
          <div className="flex-1 flex items-center justify-center text-sm text-muted-foreground">
            Select or create a Council room to begin.
          </div>
        )}
      </div>
    </div>
  );
}
