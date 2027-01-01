"use client";

import { useState } from "react";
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
import { SeriesPickerContainer, type Series } from "@/features/tracker";

interface OpenVaultFormProps {
  /** Resolves to true once the dialog can close. */
  onOpenVault: (series: Series) => Promise<boolean>;
  onDone: () => void;
}

function OpenVaultForm({ onOpenVault, onDone }: OpenVaultFormProps) {
  const [series, setSeries] = useState<Series | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  return (
    <div className="flex min-w-0 flex-col gap-4">
      <SeriesPickerContainer value={series} onValueChange={setSeries} />
      <p role="status" className="text-sm break-words text-muted-foreground">
        {series ? `Chosen: ${series.title}` : "Choose a series first."}
      </p>
      <DialogFooter>
        <DialogClose render={<Button type="button" variant="outline" disabled={isBusy} />}>
          Cancel
        </DialogClose>
        <Button
          type="button"
          disabled={!series || isBusy}
          onClick={async () => {
            if (!series) return;
            setIsBusy(true);
            if (await onOpenVault(series)) onDone();
            else setIsBusy(false);
          }}
        >
          {isBusy ? "Opening…" : "Open vault"}
        </Button>
      </DialogFooter>
    </div>
  );
}

interface OpenVaultDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onOpenVault: (series: Series) => Promise<boolean>;
}

/** Picks the series a new vault is about. */
export function OpenVaultDialog({ open, onOpenChange, onOpenVault }: OpenVaultDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Open a vault</DialogTitle>
          <DialogDescription>
            Members talk about one series in it, and each post stays hidden until they get that far.
          </DialogDescription>
        </DialogHeader>
        {open && <OpenVaultForm onOpenVault={onOpenVault} onDone={() => onOpenChange(false)} />}
      </DialogContent>
    </Dialog>
  );
}
