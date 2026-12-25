"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { formatPeriodLabel } from "../model/apex-format";
import type { ApexCategory, ApexPeriodType } from "../model/apex-types";
import { ALL_SCOPES } from "../model/hof-view";

const LOAD_OLDER = "load-older";

export interface HofPeriodPickerProps {
  periodType: ApexPeriodType;
  /** Keys to offer, newest first. */
  options: string[];
  /** The period on screen; empty until the server has said which one is the latest. */
  value: string;
  onChange: (periodKey: string) => void;
  hasMore: boolean;
  isLoadingMore: boolean;
  loadMoreFailed: boolean;
  onLoadMore: () => void;
}

export function HofPeriodPicker({
  periodType,
  options,
  value,
  onChange,
  hasMore,
  isLoadingMore,
  loadMoreFailed,
  onLoadMore,
}: HofPeriodPickerProps) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const keepOpen = useRef(false);
  const listRef = useRef<HTMLDivElement>(null);
  /** Where "Load older" was; the first period it loads takes that place, and then the focus. */
  const olderIndex = useRef<number | null>(null);
  const olderLabel = isLoadingMore ? "Loading…" : loadMoreFailed ? "Couldn’t load. Try again" : "Load older";

  useEffect(() => {
    if (olderIndex.current === null || options.length <= olderIndex.current) return;
    // The last page removes "Load older", and the focus on it would be lost.
    listRef.current?.querySelectorAll<HTMLElement>('[role="option"]')[olderIndex.current]?.focus();
    olderIndex.current = null;
  }, [options.length]);

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-1.5 sm:flex-none">
      <Label htmlFor={id}>Period</Label>
      <Select
        value={value}
        open={open}
        onOpenChange={(next) => {
          // "Load older" is an option, so arrow keys reach it, but it must not close the list.
          if (!next && keepOpen.current) keepOpen.current = false;
          else setOpen(next);
        }}
        onValueChange={(next) => {
          if (next === LOAD_OLDER) {
            keepOpen.current = true;
            olderIndex.current = options.length;
            onLoadMore();
          } else if (next) {
            onChange(next);
          }
        }}
      >
        <SelectTrigger id={id} className="w-full sm:w-48">
          <SelectValue>
            {(key: string) => (key ? formatPeriodLabel(periodType, key) : "Latest")}
          </SelectValue>
        </SelectTrigger>
        <SelectContent ref={listRef} alignItemWithTrigger={false} className="max-h-72">
          {options.map((key) => (
            <SelectItem key={key} value={key}>
              {formatPeriodLabel(periodType, key)}
            </SelectItem>
          ))}
          {hasMore && <SelectItem value={LOAD_OLDER}>{olderLabel}</SelectItem>}
        </SelectContent>
      </Select>
    </div>
  );
}

export function HofScopePicker({
  categories,
  value,
  onChange,
}: {
  categories: ApexCategory[];
  value: string;
  onChange: (scope: string) => void;
}) {
  const id = useId();
  const options = [{ slug: ALL_SCOPES, name: "All categories" }, ...categories];
  // A shared link can name a category that has left the gallery; its winners are still there.
  if (!options.some(({ slug }) => slug === value)) options.push({ slug: value, name: value });

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-1.5 sm:flex-none">
      <Label htmlFor={id}>Category</Label>
      <Select value={value} onValueChange={(next) => next && onChange(next)}>
        <SelectTrigger id={id} className="w-full sm:w-48">
          <SelectValue>
            {(slug: string) => options.find((option) => option.slug === slug)?.name ?? slug}
          </SelectValue>
        </SelectTrigger>
        <SelectContent alignItemWithTrigger={false} className="max-h-72">
          {options.map(({ slug, name }) => (
            <SelectItem key={slug} value={slug}>
              {name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </div>
  );
}
