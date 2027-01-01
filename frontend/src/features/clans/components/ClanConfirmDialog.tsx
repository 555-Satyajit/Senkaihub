"use client";

import { useId, useState } from "react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ClanConfirmation } from "../model/clan-confirmation";

function ConfirmForm({
  confirmation: { title, text, confirmLabel, isHarmless, note, mustType, onConfirm },
  onDone,
}: {
  confirmation: ClanConfirmation;
  onDone: () => void;
}) {
  const id = useId();
  const [typed, setTyped] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const isLocked = mustType !== undefined && typed.trim() !== mustType;

  return (
    <form
      className="grid gap-4"
      onSubmit={async (event) => {
        event.preventDefault();
        if (isLocked || isBusy) return;
        setIsBusy(true);
        if (await onConfirm(typed.trim())) onDone();
        else setIsBusy(false);
      }}
    >
      <AlertDialogHeader>
        <AlertDialogTitle>{title}</AlertDialogTitle>
        <AlertDialogDescription>{text}</AlertDialogDescription>
      </AlertDialogHeader>
      {(note || mustType !== undefined) && (
        <div className="flex min-w-0 flex-col gap-1.5">
          <Label htmlFor={id} className="leading-normal break-words">
            {note ? note.label : `Type ${mustType} to confirm`}
          </Label>
          <Input
            id={id}
            value={typed}
            maxLength={note?.maxLength}
            autoComplete="off"
            onChange={(event) => setTyped(event.target.value)}
            className="h-10"
          />
        </div>
      )}
      <AlertDialogFooter>
        <AlertDialogCancel type="button" disabled={isBusy}>
          Cancel
        </AlertDialogCancel>
        <AlertDialogAction
          type="submit"
          variant={isHarmless ? "default" : "destructive"}
          disabled={isLocked || isBusy}
        >
          {isBusy ? "Working…" : confirmLabel}
        </AlertDialogAction>
      </AlertDialogFooter>
    </form>
  );
}

interface ClanConfirmDialogProps {
  /** What is being asked, or null while nothing is. */
  confirmation: ClanConfirmation | null;
  onClose: () => void;
}

/** Asks before something that can't be undone, or that shows what was hidden. */
export function ClanConfirmDialog({ confirmation, onClose }: ClanConfirmDialogProps) {
  return (
    <AlertDialog open={confirmation !== null} onOpenChange={(open) => !open && onClose()}>
      <AlertDialogContent>
        {confirmation && <ConfirmForm confirmation={confirmation} onDone={onClose} />}
      </AlertDialogContent>
    </AlertDialog>
  );
}
