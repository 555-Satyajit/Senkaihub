"use client";

import type { ReactNode } from "react";
import { Sparkles } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { EditProfileForm, type EditProfileFormProps } from "./EditProfileForm";

// The default selected style barely shows on this dark header.
const TAB_CLASSES = "px-3 data-active:bg-primary/20 dark:data-active:bg-primary/20 dark:data-active:border-primary/40";

interface EditProfileDialogProps extends Omit<EditProfileFormProps, "onSaved"> {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Content of the "Art profiles" tab. Mounted when the tab is opened. */
  artProfiles: ReactNode;
}

export function EditProfileDialog({ open, onOpenChange, artProfiles, ...formProps }: EditProfileDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-[560px] p-0 bg-card border-border/80 shadow-2xl rounded-2xl overflow-hidden focus:outline-none">
        {/* DialogContent unmounts when closed, so the form resets on every open. */}
        <Tabs defaultValue="profile" className="gap-0">
          <DialogHeader className="gap-3 px-6 py-4 border-b border-border/50 bg-secondary/30">
            <DialogTitle className="font-heading font-black text-base sm:text-lg text-foreground flex items-center gap-2">
              <Sparkles aria-hidden="true" className="w-4 h-4 text-accent" />
              Edit Hunter Profile
            </DialogTitle>
            <TabsList>
              <TabsTrigger value="profile" className={TAB_CLASSES}>
                Profile
              </TabsTrigger>
              <TabsTrigger value="art-profiles" className={TAB_CLASSES}>
                Art profiles
              </TabsTrigger>
            </TabsList>
          </DialogHeader>
          {/* Kept mounted so unsaved edits survive a look at the other tab. */}
          <TabsContent value="profile" keepMounted>
            <EditProfileForm {...formProps} onSaved={() => onOpenChange(false)} />
          </TabsContent>
          <TabsContent value="art-profiles">{artProfiles}</TabsContent>
        </Tabs>
      </DialogContent>
    </Dialog>
  );
}
