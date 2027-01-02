"use client";

import { useMemo, useRef, useState } from "react";
import { useCurrentUser } from "@/features/auth";
import { useBlockedAccounts } from "@/features/privacy";
import { ChatComposer } from "../components/ChatComposer";
import { ChatMessageActions } from "../components/ChatMessageActions";
import { ChatMessageList } from "../components/ChatMessageList";
import { ChatMessageRow } from "../components/ChatMessageRow";
import { ChatNotice } from "../components/ChatNotice";
import { ChatSendStatus } from "../components/ChatSendStatus";
import { useMarkRoomRead, useMuteMember } from "../hooks/use-chat-rooms";
import { useChatScroll } from "../hooks/use-chat-scroll";
import { runClanAction } from "../hooks/use-clan-actions";
import { useClanMembers } from "../hooks/use-clans";
import { useMessageAnnouncer } from "../hooks/use-message-announcer";
import { usePageVisible } from "../hooks/use-page-visible";
import type { useRoomLog } from "../hooks/use-room-log";
import type { ChatMessage, ChatQuote, ChatRoom, ClanDetails, MuteHours } from "../model/clan";
import { displayName } from "../model/clan-labels";
import { groupMessages, type ChatEntry } from "../model/message-groups";
import { newestId } from "../model/message-list";
import { messageRights } from "../model/message-rights";
import { muteEnd } from "../model/mute";
import { ChatMessageDialogsContainer, type MessageQuestion } from "./ChatMessageDialogsContainer";

interface ChatConversationContainerProps {
  clan: ClanDetails;
  room: ChatRoom;
  mutedUntil: string | null;
  chat: ReturnType<typeof useRoomLog>;
}

/** A loaded room: the conversation, and the place to write. */
export function ChatConversationContainer({
  clan,
  room,
  mutedUntil,
  chat,
}: ChatConversationContainerProps) {
  const { log } = chat;
  const { user } = useCurrentUser();
  const username = user?.username ?? "";
  const members = useClanMembers(clan.slug);
  const mute = useMuteMember(clan.slug);
  const isPageVisible = usePageVisible();
  const blockedAccounts = useBlockedAccounts().data;
  const blocked = useMemo(
    () => new Set(blockedAccounts?.map((person) => person.username)),
    [blockedAccounts],
  );
  const [shownIds, setShownIds] = useState<ReadonlySet<number>>(new Set());
  const announcement = useMessageAnnouncer(log, username, blocked);
  const [replyTo, setReplyTo] = useState<ChatQuote | null>(null);
  const [question, setQuestion] = useState<MessageQuestion>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const scroll = useChatScroll({
    log,
    // Reaching the top tries once. After a failure the button asks.
    onNearTop: () => !chat.isOlderError && chat.loadOlder(),
    onBottom: chat.trim,
  });
  useMarkRoomRead({
    slug: clan.slug,
    roomId: room.id,
    seenId: scroll.isAtNewest && isPageVisible ? newestId(log) : null,
    hasUnread: room.unread_count > 0,
  });

  const canWrite = !mutedUntil && !clan.is_suspended;
  const reply = ({ id, author, body, deleted }: ChatMessage) => {
    setReplyTo({ id, author, body, deleted });
    inputRef.current?.focus();
  };
  const setMute = ({ author }: ChatMessage, hours: MuteHours | null) =>
    void runClanAction(
      () => mute.mutateAsync({ username: author.username, hours }),
      hours ? `${displayName(author)} is muted.` : `${displayName(author)} can write again.`,
    );

  const jumpToMessage = (messageId: number) => {
    const container = scroll.listRef.current;
    if (!container) return;
    const target = container.querySelector<HTMLElement>(`[data-message-id="${messageId}"]`);
    if (!target) return;
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    target.classList.add("bg-secondary/60");
    window.setTimeout(() => {
      target.classList.remove("bg-secondary/60");
    }, 950);
  };

  const renderEntry = (entry: ChatEntry, isFirstInGroup: boolean) => {
    if ("outgoing" in entry) {
      const { outgoing } = entry;
      return (
        <ChatMessageRow
          key={entry.key}
          entry={entry}
          isOwn
          showAuthor={false}
          onJumpToQuote={jumpToMessage}
          status={
            <ChatSendStatus
              error={outgoing.error}
              onRetry={() => chat.retry(outgoing)}
              onDiscard={() => chat.discard(outgoing.clientId)}
            />
          }
        />
      );
    }
    const { message } = entry;
    const isOwn = message.author.username === username;
    const isShown = shownIds.has(message.id);
    const isHidden = blocked.has(message.author.username) && !message.deleted && !isShown;
    const isQuoteHidden = blocked.has(entry.quote?.author.username ?? "") && !isShown;
    const author = members.data?.find((member) => member.username === message.author.username);
    return (
      <ChatMessageRow
        key={entry.key}
        entry={entry}
        isOwn={isOwn}
        showAuthor={!isOwn && isFirstInGroup}
        onShow={
          isHidden ? () => setShownIds((ids) => new Set(ids).add(message.id)) : undefined
        }
        isQuoteHidden={isQuoteHidden}
        onJumpToQuote={jumpToMessage}
        actions={
          !message.deleted &&
          !isHidden && (
            <ChatMessageActions
              message={message}
              rights={messageRights(message, { viewer: clan.viewer, username, author })}
              onReply={canWrite ? () => reply(message) : undefined}
              onReport={() => setQuestion({ about: "report", message })}
              onDelete={() => setQuestion({ about: "delete", message })}
              onMute={(hours) => setMute(message, hours)}
            />
          )
        }
      />
    );
  };

  const isEmpty = log.messages.length === 0 && log.outgoing.length === 0;
  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <ChatMessageList
        roomName={room.name}
        groups={groupMessages(log)}
        username={username}
        renderEntry={renderEntry}
        emptyText={isEmpty ? "No messages yet. Say hello." : undefined}
        hasOlder={log.hasOlder}
        isLoadingOlder={chat.isLoadingOlder}
        isOlderError={chat.isOlderError}
        onLoadOlder={chat.loadOlder}
        listRef={scroll.listRef}
        contentRef={scroll.contentRef}
        onScroll={scroll.onScroll}
        newCount={scroll.newCount}
        onShowNew={scroll.scrollToNewest}
      />
      <p aria-live="polite" className="sr-only">
        {announcement}
      </p>
      <p className="px-3 pb-1.5 text-center text-[11px] text-muted-foreground/80">
        Clan officers and SenkaiHub admins can moderate this chat.
      </p>
      {canWrite ? (
        <ChatComposer
          roomName={room.name}
          inputRef={inputRef}
          replyTo={replyTo}
          onCancelReply={() => setReplyTo(null)}
          onSend={(body) => {
            chat.send(body, replyTo);
            setReplyTo(null);
            scroll.scrollToNewest();
          }}
        />
      ) : (
        <div className="p-3 pb-[calc(0.75rem+env(safe-area-inset-bottom,0px))]">
          <ChatNotice>
            {mutedUntil
              ? `You're muted until ${muteEnd(mutedUntil)}. You can still read along.`
              : "This clan is suspended, so nobody can write here."}
          </ChatNotice>
        </div>
      )}
      <ChatMessageDialogsContainer
        question={question}
        onClose={() => setQuestion(null)}
        onDelete={chat.remove}
      />
    </div>
  );
}
