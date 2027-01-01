"use client";

import { useId, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface ImportFileStepProps {
  isBusy: boolean;
  onRead: (file: File) => void;
}

/** Choosing the list. */
export function ImportFileStep({ isBusy, onRead }: ImportFileStepProps) {
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (file && !isBusy) onRead(file);
      }}
    >
      <ol className="list-decimal space-y-1 pl-5 text-sm text-muted-foreground">
        <li>Export your list from where you keep it, as a CSV file.</li>
        <li>Its first row names the columns. You need one with titles and one with your progress.</li>
        <li>
          No list yet?{" "}
          <a
            href="/senkaihub-list-template.csv"
            download
            className="font-medium text-foreground underline underline-offset-2"
          >
            Download a template
          </a>{" "}
          and fill it in.
        </li>
      </ol>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={id}>Your list</Label>
        <Input
          id={id}
          type="file"
          required
          accept=".csv,.tsv,.txt,text/csv,text/plain"
          aria-describedby={`${id}-help`}
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          className="h-10"
        />
        <p id={`${id}-help`} className="text-xs text-muted-foreground">
          Up to 5 MB and 5,000 rows. We read titles and progress only, and don’t keep the file.
        </p>
      </div>
      <Button type="submit" size="lg" disabled={isBusy} focusableWhenDisabled className="self-end">
        {isBusy ? "Reading…" : "Read the list"}
      </Button>
    </form>
  );
}
