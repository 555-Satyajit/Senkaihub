"use client";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

interface VerifyOcDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  returnFocusRef: React.RefObject<HTMLElement | null>;
  /** Unmounted with the dialog, so every open starts with an empty form. */
  children: React.ReactNode;
}

export function VerifyOcDialog({ open, onOpenChange, returnFocusRef, children }: VerifyOcDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        finalFocus={returnFocusRef}
        className="max-h-[90dvh] overflow-y-auto overscroll-contain sm:max-w-md"
      >
        <DialogHeader>
          <DialogTitle>Verify as OC</DialogTitle>
          <DialogDescription>
            Show us how you made it to get a Verified OC badge. Only our review team sees these images.
          </DialogDescription>
        </DialogHeader>
        {children}
      </DialogContent>
    </Dialog>
  );
}
