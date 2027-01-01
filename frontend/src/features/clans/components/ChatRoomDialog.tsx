"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { ChatRoom, ChatRoomInput, ClanRole, RoleTitles } from "../model/clan";
import { CLAN_ROLES } from "../model/clan-labels";
import {
  roomAudience,
  ROOM_DESCRIPTION_MAX,
  ROOM_NAME_MAX,
  roomSlug,
} from "../model/room-list";

interface RoomFormProps {
  room: ChatRoom | null;
  titles: RoleTitles;
  /** Resolves to true once the dialog can close. */
  onSave: (input: ChatRoomInput) => Promise<boolean>;
  /** Missing for a new room and for the main one, which always stays. */
  onArchive?: () => void;
  onDone: () => void;
}

function RoomForm({ room, titles, onSave, onArchive, onDone }: RoomFormProps) {
  const id = useId();
  const [name, setName] = useState(room?.name ?? "");
  const [description, setDescription] = useState(room?.description ?? "");
  const [minRole, setMinRole] = useState<ClanRole>(room?.min_role ?? "member");
  const [isBusy, setIsBusy] = useState(false);
  return (
    <form
      className="flex min-w-0 flex-col gap-4"
      onSubmit={async (event) => {
        event.preventDefault();
        if (isBusy) return;
        setIsBusy(true);
        if (await onSave({ name, description: description.trim(), min_role: minRole })) onDone();
        else setIsBusy(false);
      }}
    >
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-name`}>Name</Label>
        <Input
          id={`${id}-name`}
          value={name}
          required
          minLength={2}
          maxLength={ROOM_NAME_MAX}
          autoComplete="off"
          autoCapitalize="none"
          placeholder="war-room"
          aria-describedby={`${id}-name-hint`}
          onChange={(event) => setName(roomSlug(event.target.value))}
          className="h-10"
        />
        <p id={`${id}-name-hint`} className="text-xs text-muted-foreground">
          Lowercase letters, numbers and hyphens.
        </p>
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-description`}>What it’s about (optional)</Label>
        <Input
          id={`${id}-description`}
          value={description}
          maxLength={ROOM_DESCRIPTION_MAX}
          autoComplete="off"
          onChange={(event) => setDescription(event.target.value)}
          className="h-10"
        />
      </div>
      {room?.is_main ? (
        <p className="text-sm text-muted-foreground">
          This is the clan’s main room. It is always open to everyone.
        </p>
      ) : (
        <div className="flex flex-col gap-1.5">
          <p id={`${id}-who`} className="text-sm font-medium">
            Who can open it
          </p>
          <RadioGroup
            aria-labelledby={`${id}-who`}
            value={minRole}
            onValueChange={(value) => setMinRole(value as ClanRole)}
          >
            {CLAN_ROLES.toReversed().map((role) => (
              <div key={role} className="flex items-center gap-3 py-1">
                <RadioGroupItem value={role} id={`${id}-${role}`} />
                <Label htmlFor={`${id}-${role}`}>{roomAudience(role, titles) ?? "Everyone"}</Label>
              </div>
            ))}
          </RadioGroup>
        </div>
      )}
      <DialogFooter>
        {onArchive && (
          <Button
            type="button"
            variant="destructive"
            disabled={isBusy}
            onClick={onArchive}
            className="sm:mr-auto"
          >
            Close room
          </Button>
        )}
        <DialogClose render={<Button type="button" variant="outline" disabled={isBusy} />}>
          Cancel
        </DialogClose>
        <Button type="submit" disabled={isBusy}>
          {isBusy ? "Saving…" : room ? "Save" : "Create room"}
        </Button>
      </DialogFooter>
    </form>
  );
}

interface ChatRoomDialogProps extends Omit<RoomFormProps, "onDone"> {
  open: boolean;
  onClose: () => void;
}

/** Makes a room, or changes one. */
export function ChatRoomDialog({ open, onClose, ...form }: ChatRoomDialogProps) {
  return (
    <Dialog open={open} onOpenChange={(isOpen) => !isOpen && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{form.room ? "Room settings" : "New room"}</DialogTitle>
          <DialogDescription>
            {form.room
              ? "Members who can’t open it any more stop seeing its messages."
              : "A place in the clan’s chat for one subject or a few people."}
          </DialogDescription>
        </DialogHeader>
        {open && <RoomForm {...form} onDone={onClose} />}
      </DialogContent>
    </Dialog>
  );
}
