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
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

const MESSAGE_MAX = 300;

interface ApplyFormProps {
  /** Resolves to true once the dialog can close. */
  onApply: (message: string) => Promise<boolean>;
  onDone: () => void;
}

function ApplyForm({ onApply, onDone }: ApplyFormProps) {
  const id = useId();
  const [message, setMessage] = useState("");
  const [isSending, setIsSending] = useState(false);
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={async (event) => {
        event.preventDefault();
        setIsSending(true);
        if (await onApply(message.trim())) onDone();
        else setIsSending(false);
      }}
    >
      <div className="flex flex-col gap-1.5">
        <div className="flex items-baseline justify-between gap-2">
          <Label htmlFor={id}>Message (optional)</Label>
          <span aria-hidden="true" className="text-xs text-muted-foreground tabular-nums">
            {message.length}/{MESSAGE_MAX}
          </span>
        </div>
        <Textarea
          id={id}
          rows={4}
          maxLength={MESSAGE_MAX}
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          placeholder="Say hello, and why you'd fit in"
          className="max-h-40"
        />
      </div>
      <DialogFooter>
        <DialogClose render={<Button type="button" variant="outline" disabled={isSending} />}>
          Cancel
        </DialogClose>
        <Button type="submit" disabled={isSending}>
          {isSending ? "Sending…" : "Send application"}
        </Button>
      </DialogFooter>
    </form>
  );
}

interface ApplyToClanDialogProps {
  clanName: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onApply: (message: string) => Promise<boolean>;
}

export function ApplyToClanDialog({
  clanName,
  open,
  onOpenChange,
  onApply,
}: ApplyToClanDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>Apply to {clanName}</DialogTitle>
          <DialogDescription>The clan&apos;s officers will read it and decide.</DialogDescription>
        </DialogHeader>
        <ApplyForm onApply={onApply} onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  );
}
