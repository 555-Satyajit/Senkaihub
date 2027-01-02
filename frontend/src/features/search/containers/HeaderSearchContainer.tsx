"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Compass, Loader2, Search, Shield, Tv } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SearchClanRow } from "../components/SearchClanRow";
import { SearchSeriesRow } from "../components/SearchSeriesRow";
import { useDebouncedQuery, useRecentSearches, useSearchResults } from "../hooks/use-search";
import { searchHref } from "../model/search-types";

/** Desktop header search bar with live quick-results dropdown and Cmd/Ctrl+K shortcut. */
export function DesktopSearchContainer() {
  const router = useRouter();
  const pathname = usePathname();
  const isSearchPage = pathname === "/search";
  const wrapperRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const [value, setValue] = useState("");
  const [isOpen, setIsOpen] = useState(false);

  const debounced = useDebouncedQuery(value, 250);
  const results = useSearchResults(debounced);
  const recent = useRecentSearches();

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        inputRef.current?.focus();
        setIsOpen(true);
      } else if (event.key === "Escape") {
        setIsOpen(false);
        inputRef.current?.blur();
      }
    };
    const onClickOutside = (event: MouseEvent) => {
      if (wrapperRef.current && !wrapperRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    document.addEventListener("mousedown", onClickOutside);
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.removeEventListener("mousedown", onClickOutside);
    };
  }, []);

  const submit = (raw: string) => {
    const trimmed = raw.trim();
    setIsOpen(false);
    if (!trimmed) {
      router.push("/search");
      return;
    }
    recent.add(trimmed);
    router.push(searchHref(trimmed));
  };

  const clanItems = (results.clans.data ?? []).slice(0, 3);
  const seriesItems = (results.series.data ?? []).slice(0, 3);
  const hasQuery = value.trim().length > 0;
  // On /search the page itself displays full live results, so skip the floating dropdown.
  const showDropdown = isOpen && !isSearchPage;

  return (
    <div ref={wrapperRef} className="relative hidden h-[52px] w-full max-w-[526px] md:block xl:max-w-[580px]">
      <form
        role="search"
        aria-label="Global search"
        onSubmit={(event) => {
          event.preventDefault();
          submit(value);
        }}
        className="relative h-full w-full"
      >
        <Search
          aria-hidden="true"
          focusable="false"
          className="pointer-events-none absolute top-1/2 left-5 !size-5 -translate-y-1/2 stroke-[2.2] text-muted-foreground"
        />
        <Input
          ref={inputRef}
          type="search"
          value={value}
          onFocus={() => setIsOpen(true)}
          onChange={(event) => {
            const next = event.target.value;
            setValue(next);
            setIsOpen(true);
            if (isSearchPage) {
              const currentParams = new URLSearchParams(window.location.search);
              const tab = (currentParams.get("tab") ?? "all") as "all" | "clans" | "series" | "posts" | "people";
              window.history.replaceState(null, "", searchHref(next, tab));
            }
          }}
          aria-label="Search clans, series, posts, and people"
          placeholder="Search clans, series, posts, people"
          className="h-full w-full rounded-[18px] border border-border/80 bg-card pr-16 pl-14 text-[15px] text-foreground shadow-sm transition-all placeholder:font-medium placeholder:text-muted-foreground hover:border-border focus-visible:border-primary focus-visible:ring-2 focus-visible:ring-primary/20"
        />
        {!hasQuery && (
          <kbd
            aria-hidden="true"
            className="pointer-events-none absolute top-1/2 right-4 hidden -translate-y-1/2 items-center rounded-[6px] border border-border/70 bg-secondary/70 px-1.5 py-0.5 font-sans text-[11px] font-medium text-muted-foreground lg:inline-flex"
          >
            Ctrl K
          </kbd>
        )}
      </form>

      {showDropdown && (
        <div className="absolute top-[calc(100%+8px)] right-0 left-0 z-50 overflow-hidden rounded-[14px] border border-border/60 bg-card p-2 shadow-xl">
          {!hasQuery ? (
            <div className="flex flex-col gap-2 p-1">
              {recent.items.length > 0 && (
                <div className="flex flex-col gap-0.5">
                  <p className="px-2 py-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
                    Recent
                  </p>
                  {recent.items.slice(0, 5).map((term) => (
                    <button
                      key={term}
                      type="button"
                      onClick={() => {
                        setValue(term);
                        submit(term);
                      }}
                      className="flex cursor-pointer items-center gap-2 rounded-[8px] px-2 py-2 text-left text-sm text-foreground hover:bg-secondary/50"
                    >
                      <Search aria-hidden="true" className="size-3.5 text-muted-foreground" />
                      <span className="truncate">{term}</span>
                    </button>
                  ))}
                </div>
              )}

              <div className={recent.items.length > 0 ? "border-t border-border/40 pt-2" : ""}>
                <p className="px-2 py-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
                  Explore
                </p>
                <div className="flex flex-col gap-0.5">
                  <Link
                    href="/search"
                    onClick={() => setIsOpen(false)}
                    className="flex items-center gap-3 rounded-[8px] px-2 py-2 text-sm text-foreground transition-colors hover:bg-secondary/50"
                  >
                    <Compass aria-hidden="true" className="size-4 text-primary" />
                    <span>Explore posts &amp; media</span>
                  </Link>
                  <Link
                    href="/clans"
                    onClick={() => setIsOpen(false)}
                    className="flex items-center gap-3 rounded-[8px] px-2 py-2 text-sm text-foreground transition-colors hover:bg-secondary/50"
                  >
                    <Shield aria-hidden="true" className="size-4 text-muted-foreground" />
                    <span>Browse clans</span>
                  </Link>
                  <Link
                    href="/chronicles?tab=akashic"
                    onClick={() => setIsOpen(false)}
                    className="flex items-center gap-3 rounded-[8px] px-2 py-2 text-sm text-foreground transition-colors hover:bg-secondary/50"
                  >
                    <Tv aria-hidden="true" className="size-4 text-muted-foreground" />
                    <span>Akashic Records (series)</span>
                  </Link>
                </div>
              </div>
            </div>
          ) : (
            <div className="flex flex-col gap-2 p-1">
              {(results.clans.isPending || results.series.isPending) &&
                clanItems.length === 0 &&
                seriesItems.length === 0 && (
                  <p className="flex items-center gap-2 px-2 py-3 text-xs text-muted-foreground">
                    <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
                    Searching…
                  </p>
                )}

              {clanItems.length > 0 && (
                <div>
                  <p className="px-2 pb-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
                    Clans
                  </p>
                  <div className="divide-y divide-border/30 px-1">
                    {clanItems.map((clan) => (
                      <SearchClanRow
                        key={clan.slug}
                        clan={clan}
                        onNavigate={() => {
                          recent.add(value);
                          setIsOpen(false);
                        }}
                      />
                    ))}
                  </div>
                </div>
              )}

              {seriesItems.length > 0 && (
                <div className={clanItems.length > 0 ? "border-t border-border/40 pt-2" : ""}>
                  <p className="px-2 pb-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
                    Series
                  </p>
                  <div className="divide-y divide-border/30 px-1">
                    {seriesItems.map((item) => (
                      <SearchSeriesRow
                        key={item.id}
                        series={item}
                        onNavigate={() => {
                          recent.add(value);
                          setIsOpen(false);
                        }}
                      />
                    ))}
                  </div>
                </div>
              )}

              {!results.clans.isPending &&
                !results.series.isPending &&
                clanItems.length === 0 &&
                seriesItems.length === 0 && (
                  <p className="px-2 py-3 text-xs text-muted-foreground">
                    No instant matches for &ldquo;{value.trim()}&rdquo;.
                  </p>
                )}

              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => submit(value)}
                className="mt-1 h-8 w-full justify-center rounded-[8px] border-t border-border/40 text-xs font-semibold text-primary"
              >
                See all results for &ldquo;{value.trim()}&rdquo;
              </Button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/** Mobile magnifying glass button that opens the Instagram-style /search page. */
export function MobileSearchButton() {
  return (
    <Link
      href="/search"
      aria-label="Search clans, series, posts, and people"
      className="flex h-9 w-9 items-center justify-center rounded-xl border border-border/80 bg-card p-0 text-muted-foreground shadow-sm transition-all hover:bg-secondary hover:text-foreground"
    >
      <Search aria-hidden="true" focusable="false" className="size-4 stroke-[2.2]" />
    </Link>
  );
}
