"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { BookOpen } from "lucide-react";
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
import { useCurrentUser } from "@/features/auth";
import { ApiRequestError } from "@/lib/api/errors";
import { AkashicRecordsTab } from "../components/AkashicRecordsTab";
import { ChronicleEntryCard } from "../components/ChronicleEntryCard";
import { EditProgressDialog } from "../components/EditProgressDialog";
import { OracleSection } from "../components/OracleSection";
import { useBrowseSeries } from "../hooks/use-browse-series";
import {
  useMyProgress,
  useRemoveJournalEntry,
  useUpdateJournalProgress,
} from "../hooks/use-my-progress";
import {
  CHRONICLES_TABS,
  countProgressByKind,
  filterProgressByKind,
  KIND_FILTERS,
  parseChroniclesTab,
  type ChroniclesTab,
  type KindFilter,
} from "../model/chronicles";
import type { Progress, Series } from "../model/series";
import { ImportListContainer } from "./ImportListContainer";

function saveErrorText(error: unknown): string {
  if (error instanceof ApiRequestError && error.status < 500 && error.body?.message) {
    return error.body.message;
  }
  return "Could not save progress. Please try again.";
}

/** Main Chronicles workspace: Journal, Oracle, and Akashic Records. */
export function ChroniclesContainer() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const activeTab = parseChroniclesTab(searchParams.get("tab"));
  const { user, isLoading: isUserLoading } = useCurrentUser();

  const [journalFilter, setJournalFilter] = useState<KindFilter>("all");
  const [browseQuery, setBrowseQuery] = useState("");
  const [browseFilter, setBrowseFilter] = useState<KindFilter>("all");
  const [editing, setEditing] = useState<{ series: Series; unit: number } | null>(null);
  const [removing, setRemoving] = useState<Progress | null>(null);

  const progressQuery = useMyProgress(Boolean(user));
  const updateProgress = useUpdateJournalProgress();
  const removeEntry = useRemoveJournalEntry();
  const browse = useBrowseSeries(browseQuery, browseFilter);

  const entries = useMemo(() => progressQuery.data ?? [], [progressQuery.data]);
  const counts = useMemo(() => countProgressByKind(entries), [entries]);
  const visibleEntries = useMemo(
    () => filterProgressByKind(entries, journalFilter),
    [entries, journalFilter],
  );
  const trackedUnits = useMemo(() => {
    const map = new Map<number, number>();
    for (const item of entries) map.set(item.series.id, item.unit);
    return map;
  }, [entries]);

  const setTab = (tab: ChroniclesTab) => {
    const params = new URLSearchParams(searchParams.toString());
    if (tab === "journal") params.delete("tab");
    else params.set("tab", tab);
    const qs = params.toString();
    router.replace(qs ? `/chronicles?${qs}` : "/chronicles", { scroll: false });
  };

  const handleIncrement = (entry: Progress) => {
    updateProgress.mutate(
      { seriesId: entry.series.id, unit: entry.unit + 1 },
      {
        onError: (error) => toast.add({ type: "error", title: saveErrorText(error) }),
      },
    );
  };

  const handleSave = (series: Series, unit: number) => {
    updateProgress.mutate(
      { seriesId: series.id, unit },
      {
        onSuccess: () => {
          setEditing(null);
          toast.add({ type: "success", title: `Updated ${series.title}.` });
        },
      },
    );
  };

  const handleConfirmRemove = () => {
    if (!removing) return;
    const title = removing.series.title;
    removeEntry.mutate(removing.series.id, {
      onSuccess: () => {
        setRemoving(null);
        toast.add({ type: "success", title: `Removed ${title} from Journal.` });
      },
      onError: (error) => toast.add({ type: "error", title: saveErrorText(error) }),
    });
  };

  const isMutating = updateProgress.isPending || removeEntry.isPending;

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-5">
      {/* Compact Header */}
      <header className="flex items-center justify-between gap-3">
        <h1 className="font-heading text-2xl font-black tracking-tight text-foreground sm:text-3xl">
          Chronicles
        </h1>
        {user && activeTab === "journal" && entries.length > 0 && (
          <ImportListContainer
            size="sm"
            label="Import"
            onChanged={() => progressQuery.refetch()}
          />
        )}
      </header>

      {/* Underline Tab Bar */}
      <div
        role="tablist"
        aria-label="Chronicles sections"
        className="no-scrollbar flex items-center gap-6 overflow-x-auto border-b border-border/50"
      >
        {CHRONICLES_TABS.map((tab) => {
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => setTab(tab.id)}
              className={`relative shrink-0 cursor-pointer whitespace-nowrap pb-3 font-heading text-sm font-bold transition-colors ${
                isActive ? "text-foreground" : "text-muted-foreground hover:text-foreground"
              }`}
            >
              {tab.label}
              {isActive && (
                <span
                  aria-hidden="true"
                  className="absolute right-0 bottom-0 left-0 h-0.5 rounded-full bg-primary"
                />
              )}
            </button>
          );
        })}
      </div>

      {/* Journal Tab */}
      {activeTab === "journal" && (
        <section aria-label="Your Journal" className="flex flex-col gap-5">
          {!isUserLoading && !user ? (
            <div className="flex flex-col items-start gap-3 border-t border-border/40 py-8 sm:py-10">
              <h2 className="font-heading text-lg font-bold text-foreground">
                Sign in to keep your Journal
              </h2>
              <p className="max-w-md text-sm text-muted-foreground">
                Your progress stays private and unlocks Spoiler Vaults inside your clans.
              </p>
              <Button render={<Link href="/login" />} className="rounded-[8px]">
                Sign in
              </Button>
            </div>
          ) : progressQuery.isError ? (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 rounded-[10px] border border-destructive/40 bg-destructive/10 px-4 py-3 text-sm"
            >
              <span>Could not load your Journal. Please try again.</span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void progressQuery.refetch()}
              >
                Try again
              </Button>
            </div>
          ) : isUserLoading || progressQuery.isPending ? (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              {Array.from({ length: 4 }, (_, index) => (
                <div
                  key={index}
                  aria-hidden="true"
                  className="h-28 animate-pulse rounded-[12px] bg-secondary/45"
                />
              ))}
            </div>
          ) : (
            <>
              {entries.length > 0 && (
                <div className="no-scrollbar flex flex-nowrap items-center gap-1.5 overflow-x-auto pb-0.5">
                  {KIND_FILTERS.map((filter) => {
                    const active = journalFilter === filter.id;
                    return (
                      <button
                        key={filter.id}
                        type="button"
                        aria-pressed={active}
                        onClick={() => setJournalFilter(filter.id)}
                        className={`h-8 shrink-0 cursor-pointer rounded-[8px] px-3 text-xs font-semibold whitespace-nowrap tabular-nums transition-colors ${
                          active
                            ? "bg-primary text-primary-foreground"
                            : "bg-secondary/50 text-muted-foreground hover:bg-secondary hover:text-foreground"
                        }`}
                      >
                        {filter.label} ({counts[filter.id]})
                      </button>
                    );
                  })}
                </div>
              )}

              {visibleEntries.length === 0 ? (
                <div className="mx-auto flex w-full max-w-md flex-col items-start gap-3 py-8 sm:py-12">
                  <BookOpen aria-hidden="true" className="size-6 text-muted-foreground" />
                  <h2 className="font-heading text-lg font-bold text-foreground">
                    {entries.length === 0
                      ? "Your Journal is empty"
                      : `No ${journalFilter} in your Journal yet`}
                  </h2>
                  <p className="text-sm leading-relaxed text-muted-foreground">
                    Track the anime and manga you watch or read, unlock clan Spoiler Vaults, and
                    train Oracle on your taste.
                  </p>
                  <div className="flex flex-wrap items-center gap-2.5 pt-1">
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => setTab("akashic")}
                      className="h-9 rounded-[8px] px-4 text-xs font-semibold"
                    >
                      Browse Akashic Records
                    </Button>
                    <ImportListContainer
                      size="sm"
                      label="Import a list"
                      onChanged={() => progressQuery.refetch()}
                    />
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-x-8 gap-y-4 lg:grid-cols-2">
                  {visibleEntries.map((entry) => (
                    <ChronicleEntryCard
                      key={entry.series.id}
                      entry={entry}
                      isBusy={isMutating}
                      onIncrement={handleIncrement}
                      onEdit={(item) => {
                        updateProgress.reset();
                        setEditing({ series: item.series, unit: item.unit });
                      }}
                      onRemove={setRemoving}
                    />
                  ))}
                </div>
              )}
            </>
          )}
        </section>
      )}

      {/* Oracle Tab */}
      {activeTab === "oracle" && (
        <OracleSection
          totalTracked={counts.all}
          onOpenAkashic={() => setTab("akashic")}
        />
      )}

      {/* Akashic Records Tab */}
      {activeTab === "akashic" && (
        <AkashicRecordsTab
          query={browseQuery}
          onQueryChange={setBrowseQuery}
          kindFilter={browseFilter}
          onKindFilterChange={setBrowseFilter}
          items={browse.items}
          trackedUnits={trackedUnits}
          isPending={browse.isPending}
          isRefreshing={browse.isRefreshing}
          isInitialError={browse.isInitialError}
          isNextPageError={browse.isNextPageError}
          hasNextPage={browse.hasNextPage}
          isFetchingNextPage={browse.isFetchingNextPage}
          onLoadMore={browse.fetchNextPage}
          onRetryInitial={browse.retryInitial}
          onRetryNextPage={browse.retryNextPage}
          onSelectSeries={(series, currentUnit) => {
            if (!user) {
              router.push("/login");
              return;
            }
            updateProgress.reset();
            setEditing({ series, unit: currentUnit });
          }}
        />
      )}

      <EditProgressDialog
        series={editing?.series ?? null}
        initialUnit={editing?.unit ?? 0}
        isSaving={updateProgress.isPending}
        errorMessage={updateProgress.isError ? saveErrorText(updateProgress.error) : null}
        onClose={() => setEditing(null)}
        onSave={handleSave}
      />

      <Dialog open={removing !== null} onOpenChange={(open) => !open && setRemoving(null)}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Remove from Journal?</DialogTitle>
            <DialogDescription>
              {removing
                ? `Your progress for ${removing.series.title} will be removed. Spoiler Vault posts beyond it will lock again.`
                : ""}
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              disabled={removeEntry.isPending}
              onClick={() => setRemoving(null)}
            >
              Cancel
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={removeEntry.isPending}
              onClick={handleConfirmRemove}
            >
              {removeEntry.isPending ? "Removing…" : "Remove"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
