"use client";

import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EditProfileForm, type EditProfileFormProps } from "./EditProfileForm";

interface EditProfileDialogProps extends Omit<EditProfileFormProps, "onSaved"> {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function EditProfileDialog({ open, onOpenChange, ...formProps }: EditProfileDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-[560px] p-0 bg-card border-border/80 shadow-2xl rounded-2xl overflow-hidden focus:outline-none">
        {/* DialogContent unmounts when closed, so the form resets on every open. */}
        <EditProfileForm {...formProps} onSaved={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  );
}
