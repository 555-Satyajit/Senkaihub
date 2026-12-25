"use client";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ReportPostForm, type ReportPostFormProps } from "./ReportPostForm";

interface ReportPostDialogProps extends ReportPostFormProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  returnFocusRef: React.RefObject<HTMLElement | null>;
}

export function ReportPostDialog({ open, onOpenChange, onSubmit, returnFocusRef }: ReportPostDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        finalFocus={returnFocusRef}
        className="max-h-[90dvh] overflow-y-auto overscroll-contain sm:max-w-md"
      >
        <DialogHeader>
          <DialogTitle>Report post</DialogTitle>
          <DialogDescription>
            Tell us what’s wrong. The author won’t know who reported it.
          </DialogDescription>
        </DialogHeader>
        {/* Unmounted with the dialog, so every open starts with an empty form. */}
        <ReportPostForm onSubmit={onSubmit} />
      </DialogContent>
    </Dialog>
  );
}
