"use client";

import { useId, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { DialogFooter } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

const TITLE_MAX = 120;
const CAPTION_MAX = 2000;

export interface EntryFormValues {
  title: string;
  caption: string;
  category_slug: string;
}

interface EntryFormProps {
  categories: { value: string; label: string }[];
  categoriesState: "loading" | "failed" | "ready";
  onRetryCategories: () => void;
  /** The image was uploaded and checked. */
  hasImage: boolean;
  isSending: boolean;
  problem: string | null;
  onSubmit: (values: EntryFormValues) => void;
  onCancel: () => void;
  /** The image field. */
  children: ReactNode;
}

const CATEGORY_PLACEHOLDER = {
  loading: "Loading…",
  failed: "Not loaded",
  ready: "Choose a category",
};

export function EntryForm({
  categories,
  categoriesState,
  onRetryCategories,
  hasImage,
  isSending,
  problem,
  onSubmit,
  onCancel,
  children,
}: EntryFormProps) {
  const id = useId();
  const [title, setTitle] = useState("");
  const [caption, setCaption] = useState("");
  const [chosen, setChosen] = useState<string | null>(null);
  // With a single category there is nothing to choose.
  const category = chosen ?? (categories.length === 1 ? categories[0].value : null);
  const canSend = hasImage && title.trim() !== "" && category !== null && !isSending;

  return (
    <form
      className="flex min-w-0 flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        if (!canSend) return;
        onSubmit({ title: title.trim(), caption: caption.trim(), category_slug: category });
      }}
    >
      {children}
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-title`}>Title</Label>
        <Input
          id={`${id}-title`}
          value={title}
          maxLength={TITLE_MAX}
          required
          autoComplete="off"
          onChange={(event) => setTitle(event.target.value)}
          className="h-10"
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label htmlFor={`${id}-caption`}>Caption (optional)</Label>
        <Textarea
          id={`${id}-caption`}
          rows={3}
          value={caption}
          maxLength={CAPTION_MAX}
          onChange={(event) => setCaption(event.target.value)}
          className="max-h-40"
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <Label id={`${id}-category`}>Category</Label>
        <Select items={categories} value={category} onValueChange={setChosen}>
          <SelectTrigger aria-labelledby={`${id}-category`} className="w-full">
            <SelectValue placeholder={CATEGORY_PLACEHOLDER[categoriesState]} />
          </SelectTrigger>
          <SelectContent align="start">
            {categories.map(({ value, label }) => (
              <SelectItem key={value} value={value}>
                {label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {categoriesState === "failed" && (
          <p role="alert" className="flex items-center gap-2 text-sm text-foreground">
            We couldn&apos;t load the categories.
            <Button type="button" variant="outline" size="sm" onClick={onRetryCategories}>
              Try again
            </Button>
          </p>
        )}
        {categoriesState === "ready" && categories.length === 0 && (
          <p className="text-sm text-muted-foreground">No category takes war entries right now.</p>
        )}
      </div>
      {problem && (
        <p role="alert" className="text-sm text-destructive">
          {problem}
        </p>
      )}
      <DialogFooter>
        <Button type="button" variant="outline" disabled={isSending} onClick={onCancel}>
          Cancel
        </Button>
        <Button type="submit" disabled={!canSend}>
          {isSending ? "Sending…" : "Submit"}
        </Button>
      </DialogFooter>
    </form>
  );
}
