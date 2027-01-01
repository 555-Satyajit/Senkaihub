"use client";

import type { ReactNode, RefObject } from "react";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

interface ReportDialogProps {
  title: string;
  description: string;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** The control that opened the dialog; focus goes back to it. */
  returnFocusRef: RefObject<HTMLElement | null>;
  /** The form. Unmounted with the dialog, so every open starts with an empty one. */
  children: ReactNode;
}

export function ReportDialog({
  title,
  description,
  open,
  onOpenChange,
  returnFocusRef,
  children,
}: ReportDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        finalFocus={returnFocusRef}
        className="max-h-[90dvh] overflow-y-auto overscroll-contain sm:max-w-md"
      >
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  );
}
