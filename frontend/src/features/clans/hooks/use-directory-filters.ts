"use client";

import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  directoryHref,
  parseDirectoryFilters,
  type DirectoryFilters,
} from "../model/directory-filters";

const SEARCH_DELAY_MS = 300;

/**
 * Keeps the directory's search, focus and sort in the URL. Typing updates the box at once and the
 * URL after a pause.
 */
export function useDirectoryFilters() {
  const filters = parseDirectoryFilters(useSearchParams());
  const [text, setText] = useState(filters.q);
  // The search the URL last had, and the last one typed here: a change that didn't come from the
  // box (the back button, a link) replaces the text.
  const [seenQuery, setSeenQuery] = useState(filters.q);
  const [sentQuery, setSentQuery] = useState(filters.q);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  if (filters.q !== seenQuery) {
    setSeenQuery(filters.q);
    if (filters.q !== sentQuery) {
      setSentQuery(filters.q);
      setText(filters.q);
    }
  }

  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );

  // Next.js keeps useSearchParams in step with replaceState, without asking the server again.
  const show = (next: DirectoryFilters) => {
    if (timer.current) clearTimeout(timer.current);
    setSentQuery(next.q);
    window.history.replaceState(null, "", directoryHref(next));
  };

  const search = (value: string) => {
    setText(value);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      // Read the address again: the focus may have changed during the pause.
      const now = parseDirectoryFilters(new URLSearchParams(window.location.search));
      show({ ...now, q: value.trim() });
    }, SEARCH_DELAY_MS);
  };

  return {
    filters,
    text,
    search,
    /** Changes the focus or sort, taking along any search still waiting. */
    change: (changes: Partial<Pick<DirectoryFilters, "focus" | "sort">>) =>
      show({ ...filters, q: text.trim(), ...changes }),
    clear: () => {
      setText("");
      show({ ...filters, q: "", focus: null });
    },
  };
}
