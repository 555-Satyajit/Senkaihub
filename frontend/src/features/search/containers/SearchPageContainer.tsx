"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Loader2, SearchX } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { clanErrorMessage } from "@/features/clans";
import { useInfiniteFeed } from "@/features/feed";
import { RecentSearches } from "../components/RecentSearches";
import { SearchClanRow } from "../components/SearchClanRow";
import { SearchExploreGrid } from "../components/SearchExploreGrid";
import { SearchInputBar } from "../components/SearchInputBar";
import { SearchPendingTab } from "../components/SearchPendingTab";
import { SearchSeriesRow } from "../components/SearchSeriesRow";
import { useDebouncedQuery, useRecentSearches, useSearchResults } from "../hooks/use-search";
import {
  parseSearchTab,
  SEARCH_TAB_LABELS,
  SEARCH_TABS,
  searchHref,
  type SearchTab,
} from "../model/search-types";

const TAB_TRIGGER_CLASS =
  "flex-none rounded-none px-1 pb-2.5 text-sm font-semibold text-muted-foreground after:bottom-0 after:h-0 after:border-b-2 after:border-primary after:bg-transparent data-active:text-foreground";

/** Instagram-style full search page: recent searches + explore grid before typing, live tabs while typing. */
export function SearchPageContainer() {
  const router = useRouter();
  const params = useSearchParams();
  const urlQ = params.get("q") ?? "";
  const activeTab = parseSearchTab(params.get("tab"));

  const [mobileDraft, setMobileDraft] = useState<{ text: string; urlQ: string }>({
    text: urlQ,
    urlQ,
  });
  // Keep mobile input in sync if the desktop header or browser navigation changed ?q=.
  const inputValue = mobileDraft.urlQ === urlQ ? mobileDraft.text : urlQ;
  const debounced = useDebouncedQuery(inputValue, 250);
  const recent = useRecentSearches();
  const results = useSearchResults(debounced);
  const explore = useInfiniteFeed();

  const updateUrl = (q: string, tab: SearchTab) => {
    window.history.replaceState(null, "", searchHref(q, tab));
  };

  const handleChange = (next: string) => {
    setMobileDraft({ text: next, urlQ: next });
    updateUrl(next, activeTab);
  };

  const handleSubmit = (raw: string) => {
    const trimmed = raw.trim();
    if (!trimmed) return;
    recent.add(trimmed);
    setMobileDraft({ text: trimmed, urlQ: trimmed });
    updateUrl(trimmed, activeTab);
  };

  const handleClear = () => {
    setMobileDraft({ text: "", urlQ: "" });
    updateUrl("", "all");
  };

  const handleTabChange = (next: string) => {
    updateUrl(inputValue, next as SearchTab);
  };

  const clanItems = results.clans.data ?? [];
  const seriesItems = results.series.data ?? [];
  const isBusy = results.clans.isPending || results.series.isPending;
  const hasAnyError = results.clans.isError || results.series.isError;
  const showResults = inputValue.trim().length > 0;
  const effectiveQuery = results.q || inputValue.trim();

  const renderClansBlock = (limit?: number) => {
    if (results.clans.isPending) {
      return (
        <p className="flex items-center gap-2 py-4 text-xs text-muted-foreground">
          <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
          Searching clans…
        </p>
      );
    }
    if (results.clans.isError) {
      return (
        <div className="flex items-center justify-between gap-3 py-4">
          <p className="text-xs text-muted-foreground">{clanErrorMessage(results.clans.error)}</p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void results.clans.refetch()}
            className="h-7 rounded-[7px] text-xs"
          >
            Retry
          </Button>
        </div>
      );
    }
    const list = limit ? clanItems.slice(0, limit) : clanItems;
    if (list.length === 0) return null;
    return (
      <div className="divide-y divide-border/40">
        {list.map((clan) => (
          <SearchClanRow
            key={clan.slug}
            clan={clan}
            onNavigate={() => recent.add(effectiveQuery)}
          />
        ))}
      </div>
    );
  };

  const renderSeriesBlock = (limit?: number) => {
    if (results.series.isPending) {
      return (
        <p className="flex items-center gap-2 py-4 text-xs text-muted-foreground">
          <Loader2 aria-hidden="true" className="size-3.5 animate-spin" />
          Searching series…
        </p>
      );
    }
    if (results.series.isError) {
      return (
        <div className="flex items-center justify-between gap-3 py-4">
          <p className="text-xs text-muted-foreground">We couldn&apos;t search series right now.</p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void results.series.refetch()}
            className="h-7 rounded-[7px] text-xs"
          >
            Retry
          </Button>
        </div>
      );
    }
    const list = limit ? seriesItems.slice(0, limit) : seriesItems;
    if (list.length === 0) return null;
    return (
      <div className="divide-y divide-border/40">
        {list.map((item) => (
          <SearchSeriesRow
            key={item.id}
            series={item}
            onNavigate={() => recent.add(effectiveQuery)}
          />
        ))}
      </div>
    );
  };

  return (
    <div className="mx-auto flex w-full max-w-5xl min-w-0 flex-col gap-5">
      <div className="sticky top-0 z-20 -mx-3 bg-background/95 px-3 py-2.5 backdrop-blur-md md:hidden">
        <SearchInputBar
          value={inputValue}
          onChange={handleChange}
          onSubmit={handleSubmit}
          onClear={handleClear}
          onBack={() => router.back()}
          autoFocus
        />
      </div>

      {showResults && (
        <div className="hidden items-baseline justify-between gap-3 md:flex">
          <h1 className="font-heading text-2xl font-black tracking-tight text-foreground">
            Results for &ldquo;{effectiveQuery}&rdquo;
          </h1>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={handleClear}
            className="rounded-[8px] text-xs font-semibold text-muted-foreground hover:text-foreground"
          >
            Clear search
          </Button>
        </div>
      )}

      {!showResults ? (
        <div className="flex flex-col gap-6">
          <RecentSearches
            items={recent.items}
            onSelect={handleSubmit}
            onRemove={recent.remove}
            onClear={recent.clear}
          />
          <SearchExploreGrid
            posts={explore.posts}
            isLoading={explore.isLoading}
            error={explore.error}
            onRetry={explore.retry}
          />
        </div>
      ) : (
        <Tabs value={activeTab} onValueChange={handleTabChange} className="gap-5">
          <div className="overflow-x-auto border-b border-border/50">
            <TabsList variant="line" aria-label="Search categories" className="h-10 gap-5 p-0">
              {SEARCH_TABS.map((tab) => (
                <TabsTrigger key={tab} value={tab} className={TAB_TRIGGER_CLASS}>
                  {SEARCH_TAB_LABELS[tab]}
                </TabsTrigger>
              ))}
            </TabsList>
          </div>

          <TabsContent value="all" className="flex flex-col gap-6">
            {isBusy && clanItems.length === 0 && seriesItems.length === 0 ? (
              <p className="flex items-center justify-center gap-2 py-12 text-sm text-muted-foreground">
                <Loader2 aria-hidden="true" className="size-4 animate-spin" />
                Searching…
              </p>
            ) : !hasAnyError && clanItems.length === 0 && seriesItems.length === 0 ? (
              <div className="flex flex-col items-center gap-2 py-12 text-center">
                <SearchX aria-hidden="true" className="size-6 text-muted-foreground/70" />
                <p className="font-heading text-base font-bold text-foreground">
                  No matches for &ldquo;{effectiveQuery}&rdquo;
                </p>
                <p className="max-w-xs text-sm text-muted-foreground">
                  Try a different clan name, tag, or anime/manga title. Posts and people search are
                  coming soon.
                </p>
              </div>
            ) : (
              <>
                {(results.clans.isPending || results.clans.isError || clanItems.length > 0) && (
                  <section className="flex flex-col gap-2">
                    <div className="flex items-baseline justify-between gap-2">
                      <h2 className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
                        Clans
                      </h2>
                      {clanItems.length > 5 && (
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => updateUrl(inputValue, "clans")}
                          className="h-6 px-2 text-xs font-semibold text-primary"
                        >
                          See all
                        </Button>
                      )}
                    </div>
                    {renderClansBlock(5)}
                  </section>
                )}

                {(results.series.isPending || results.series.isError || seriesItems.length > 0) && (
                  <section className="flex flex-col gap-2 border-t border-border/40 pt-5">
                    <div className="flex items-baseline justify-between gap-2">
                      <h2 className="font-heading text-xs font-semibold tracking-wider text-muted-foreground uppercase">
                        Series
                      </h2>
                      {seriesItems.length > 5 && (
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => updateUrl(inputValue, "series")}
                          className="h-6 px-2 text-xs font-semibold text-primary"
                        >
                          See all
                        </Button>
                      )}
                    </div>
                    {renderSeriesBlock(5)}
                  </section>
                )}
              </>
            )}
          </TabsContent>

          <TabsContent value="clans">
            {results.clans.isPending || results.clans.isError || clanItems.length > 0 ? (
              renderClansBlock()
            ) : (
              <p className="py-12 text-center text-sm text-muted-foreground">
                No clans match &ldquo;{effectiveQuery}&rdquo;.
              </p>
            )}
          </TabsContent>

          <TabsContent value="series">
            {results.series.isPending || results.series.isError || seriesItems.length > 0 ? (
              renderSeriesBlock()
            ) : (
              <p className="py-12 text-center text-sm text-muted-foreground">
                No series match &ldquo;{effectiveQuery}&rdquo;.
              </p>
            )}
          </TabsContent>

          <TabsContent value="posts">
            <SearchPendingTab kind="posts" query={effectiveQuery} />
          </TabsContent>

          <TabsContent value="people">
            <SearchPendingTab kind="people" query={effectiveQuery} />
          </TabsContent>
        </Tabs>
      )}
    </div>
  );
}
