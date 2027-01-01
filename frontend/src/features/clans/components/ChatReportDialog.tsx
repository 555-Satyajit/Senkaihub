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
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import type { ChatMessage, ChatReportReason } from "../model/clan";
import { displayName } from "../model/clan-labels";

const REASONS: Record<ChatReportReason, string> = {
  harassment: "Harassment or bullying",
  offensive: "Offensive or hateful",
  politics_religion: "Politics or religion",
  spam: "Spam",
  other: "Something else",
};

interface ReportFormProps {
  /** Resolves to true once the dialog can close. */
  onReport: (reason: ChatReportReason) => Promise<boolean>;
  onDone: () => void;
}

function ReportForm({ onReport, onDone }: ReportFormProps) {
  const id = useId();
  const [reason, setReason] = useState<ChatReportReason | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={async (event) => {
        event.preventDefault();
        if (!reason || isBusy) return;
        setIsBusy(true);
        if (await onReport(reason)) onDone();
        else setIsBusy(false);
      }}
    >
      <RadioGroup
        aria-label="Reason"
        value={reason}
        onValueChange={(value) => setReason(value as ChatReportReason)}
      >
        {Object.entries(REASONS).map(([value, label]) => (
          <div key={value} className="flex items-center gap-3 py-1">
            <RadioGroupItem value={value} id={`${id}-${value}`} />
            <Label htmlFor={`${id}-${value}`}>{label}</Label>
          </div>
        ))}
      </RadioGroup>
      <DialogFooter>
        <DialogClose render={<Button type="button" variant="outline" disabled={isBusy} />}>
          Cancel
        </DialogClose>
        <Button type="submit" disabled={!reason || isBusy}>
          {isBusy ? "Sending…" : "Report"}
        </Button>
      </DialogFooter>
    </form>
  );
}

interface ChatReportDialogProps {
  /** What is being reported, or null while nothing is. */
  message: ChatMessage | null;
  onClose: () => void;
  onReport: (reason: ChatReportReason) => Promise<boolean>;
}

/** Sends a message to SenkaiHub's moderators. */
export function ChatReportDialog({ message, onClose, onReport }: ChatReportDialogProps) {
  return (
    <Dialog open={message !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Report this message</DialogTitle>
          <DialogDescription>
            {message && `SenkaiHub’s moderators will look at it. ${displayName(message.author)} isn’t told who reported it.`}
          </DialogDescription>
        </DialogHeader>
        {message && <ReportForm key={message.id} onReport={onReport} onDone={onClose} />}
      </DialogContent>
    </Dialog>
  );
}
