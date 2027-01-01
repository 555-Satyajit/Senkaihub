"use client";

import { useState } from "react";
import { ChatRoomDialog } from "../components/ChatRoomDialog";
import { ClanConfirmDialog } from "../components/ClanConfirmDialog";
import { useArchiveRoom, useCreateRoom, useUpdateRoom } from "../hooks/use-chat-rooms";
import { runClanAction } from "../hooks/use-clan-actions";
import type { ChatRoom, ChatRoomInput, ClanDetails } from "../model/clan";
import type { ClanConfirmation } from "../model/clan-confirmation";

export type RoomBeingEdited = ChatRoom | "new" | null;

interface ChatRoomSettingsContainerProps {
  clan: ClanDetails;
  editing: RoomBeingEdited;
  onClose: () => void;
  onCreated: (room: ChatRoom) => void;
  onArchived: () => void;
}

/** Making, changing and closing rooms, for those who may. */
export function ChatRoomSettingsContainer({
  clan,
  editing,
  onClose,
  onCreated,
  onArchived,
}: ChatRoomSettingsContainerProps) {
  const create = useCreateRoom(clan.slug);
  const update = useUpdateRoom();
  const archive = useArchiveRoom();
  const [confirmation, setConfirmation] = useState<ClanConfirmation | null>(null);
  const room = editing === "new" ? null : editing;

  const save = (input: ChatRoomInput) => {
    if (!room) {
      return runClanAction(
        async () => onCreated(await create.mutateAsync(input)),
        `${input.name} is open.`,
      );
    }
    // The main room refuses any word on who may open it.
    const { min_role, ...rest } = input;
    return runClanAction(
      () => update.mutateAsync({ id: room.id, input: room.is_main ? rest : { ...rest, min_role } }),
      "Room saved.",
    );
  };

  const askToArchive = (closing: ChatRoom) => {
    onClose();
    setConfirmation({
      title: `Close ${closing.name}?`,
      text: "Nobody can open it or read its messages any more. This can't be undone.",
      confirmLabel: "Close room",
      onConfirm: () =>
        runClanAction(async () => {
          onArchived();
          await archive.mutateAsync(closing.id);
        }, `${closing.name} was closed.`),
    });
  };

  return (
    <>
      <ChatRoomDialog
        open={editing !== null}
        onClose={onClose}
        room={room}
        titles={clan.role_titles}
        onSave={save}
        onArchive={room && !room.is_main ? () => askToArchive(room) : undefined}
      />
      <ClanConfirmDialog confirmation={confirmation} onClose={() => setConfirmation(null)} />
    </>
  );
}
