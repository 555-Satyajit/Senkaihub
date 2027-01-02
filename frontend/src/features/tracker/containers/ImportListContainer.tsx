"use client";

import { useState } from "react";
import { FileUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "@/components/ui/toast";
import { ImportColumns } from "../components/ImportColumns";
import { ImportFileStep } from "../components/ImportFileStep";
import { ImportMatches } from "../components/ImportMatches";
import { useApplyList, useReadList } from "../hooks/use-list-import";
import {
  hasColumns,
  importedText,
  importErrorText,
  importSummary,
  INITIAL_OPTIONS,
  pickedEntries,
  type ImportResult,
  type ListOptions,
  type ListRead,
} from "../model/list-import";

interface ImportFormProps {
  onChanged: () => Promise<unknown>;
  onDone: () => void;
}

function ImportForm({ onChanged, onDone }: ImportFormProps) {
  const read = useReadList();
  const apply = useApplyList(onChanged);
  const [file, setFile] = useState<File | null>(null);
  // Not read.data: the columns stay up while the file is read again.
  const [list, setList] = useState<ListRead | null>(null);
  const [options, setOptions] = useState<ListOptions>(INITIAL_OPTIONS);
  const [picked, setPicked] = useState<ReadonlySet<number>>(new Set());
  const [dryRun, setDryRun] = useState<ImportResult | null>(null);
  const isBusy = read.isPending || apply.isPending;
  const error = read.error ?? apply.error;
  const entries = list ? pickedEntries(list.matches, picked) : [];

  const startReading = (chosen: File, next: ListOptions) => {
    setFile(chosen);
    setOptions(next);
    setPicked(new Set());
    setDryRun(null);
    apply.reset();
    read.mutate(
      { file: chosen, options: next },
      {
        onSuccess: (result) => {
          setList(result);
          setOptions({ ...next, ...result.columns });
        },
      },
    );
  };

  const save = (isDryRun: boolean) =>
    apply.mutate(
      { entries, isDryRun },
      {
        onSuccess: (result) => {
          if (isDryRun) return setDryRun(result);
          toast.add({ type: "success", title: importedText(result) });
          onDone();
        },
      },
    );

  return (
    <div className="flex min-w-0 flex-col gap-4">
      {error && (
        <p role="alert" className="rounded-lg border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm">
          {importErrorText(error)}
        </p>
      )}
      {!list && (
        <ImportFileStep
          isBusy={read.isPending}
          onRead={(chosen) => startReading(chosen, INITIAL_OPTIONS)}
        />
      )}
      {list && file && (
        <>
          <ImportColumns
            names={list.column_names}
            value={options}
            disabled={isBusy}
            onValueChange={(next) => {
              if (hasColumns(next)) startReading(file, next);
              else setOptions(next);
            }}
          />
          {/* Hidden while they belong to other columns than the picked ones. */}
          {read.isSuccess && hasColumns(list.columns) && (
            <ImportMatches
              list={list}
              picked={picked}
              disabled={isBusy}
              onPickedChange={(next) => {
                setPicked(next);
                setDryRun(null); // it counted something else
              }}
            />
          )}
          <p role="status" className="text-sm font-medium text-foreground">
            {dryRun && importSummary(dryRun)}
          </p>
          <DialogFooter>
            <Button type="button" variant="outline" disabled={isBusy} onClick={onDone}>
              Cancel
            </Button>
            {/* One button for both steps, so the keyboard keeps its place. */}
            <Button
              type="button"
              focusableWhenDisabled
              disabled={isBusy || entries.length === 0 || dryRun?.updated === 0}
              onClick={() => save(dryRun === null)}
            >
              {isBusy ? "Working…" : dryRun ? "Confirm import" : "See what changes"}
            </Button>
          </DialogFooter>
        </>
      )}
    </div>
  );
}

interface ImportListContainerProps {
  onChanged: () => Promise<unknown>;
  size?: "sm" | "lg";
  label?: string;
}

/** Raises progress in many series at once from a list kept somewhere else. */
export function ImportListContainer({
  onChanged,
  size = "lg",
  label = "Import a list",
}: ImportListContainerProps) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <>
      <Button
        type="button"
        size={size}
        variant="outline"
        onClick={() => setIsOpen(true)}
        className={size === "sm" ? "h-8 rounded-[8px] px-3 text-xs font-semibold" : undefined}
      >
        <FileUp aria-hidden="true" className={size === "sm" ? "size-3.5" : undefined} />
        {label}
      </Button>
      <Dialog open={isOpen} onOpenChange={setIsOpen}>
        <DialogContent className="max-h-[90dvh] overflow-y-auto sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>Import a list</DialogTitle>
            <DialogDescription>
              Set your progress in many series at once. It only ever goes up, and nothing is saved
              until you confirm.
            </DialogDescription>
          </DialogHeader>
          {isOpen && <ImportForm onChanged={onChanged} onDone={() => setIsOpen(false)} />}
        </DialogContent>
      </Dialog>
    </>
  );
}
