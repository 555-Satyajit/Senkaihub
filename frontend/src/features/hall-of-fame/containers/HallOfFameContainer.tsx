"use client";

import { useEffect } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { HallOfFameSection } from "../components/HallOfFameSection";
import { HofPeriodPicker, HofScopePicker } from "../components/HofFilters";
import { useGalleryCategories } from "../hooks/useGalleryCategories";
import { useHallOfFame } from "../hooks/useHallOfFame";
import { useHofPeriods } from "../hooks/useHofPeriods";
import { useRecordApexShard } from "../hooks/useRecordApexShard";
import {
  ALL_SCOPES,
  HOF_PERIOD_TYPES,
  hasBrokenPeriodKey,
  hofViewHref,
  parseHofPeriodType,
  parseHofView,
  periodOptions,
  previousPeriodKey,
  type HofView,
} from "../model/hof-view";

/** The Hall of Fame tab. The URL is its only state, so a link always restores the same view. */
export function HallOfFameContainer() {
  const router = useRouter();
  const search = useSearchParams().toString();
  const view = parseHofView(search);
  const { periodType, periodKey, scope } = view;

  const winners = useHallOfFame(view);
  const archive = useHofPeriods({ periodType, scope });
  const categories = useGalleryCategories();
  const recordShard = useRecordApexShard();

  const show = (next: Partial<HofView>) =>
    router.replace(hofViewHref({ ...view, ...next }, search), { scroll: false });

  // A key that can't be right isn't left in the URL next to the latest winners.
  const cleanHref = hasBrokenPeriodKey(search) ? hofViewHref(view, search) : null;
  useEffect(() => {
    if (cleanHref) router.replace(cleanHref, { scroll: false });
  }, [cleanHref, router]);

  const shownKey = winners.data?.periodKey ?? periodKey;
  const previousKey = shownKey && previousPeriodKey(archive.periods, shownKey);

  // The archive starts at the newest period, so an old empty one may need more of it before the
  // button to the winners before it can show. A failed page waits for "Load older" instead.
  const { hasMore, isLoadingMore, loadMore } = archive;
  const searchArchive =
    winners.data?.entries.length === 0 &&
    !previousKey &&
    hasMore &&
    !isLoadingMore &&
    archive.loadMoreError === null;
  useEffect(() => {
    if (searchArchive) loadMore();
  }, [searchArchive, loadMore]);

  const listError = archive.error ?? categories.error;

  return (
    <Tabs
      value={periodType}
      onValueChange={(value) =>
        show({ periodType: parseHofPeriodType(value), periodKey: undefined })
      }
      className="gap-6"
    >
      <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <TabsList aria-label="Period length">
          {HOF_PERIOD_TYPES.map(({ value, label }) => (
            <TabsTrigger key={value} value={value} className="px-3.5 text-xs font-bold">
              {label}
            </TabsTrigger>
          ))}
        </TabsList>
        <div className="flex flex-wrap items-end gap-3">
          <HofPeriodPicker
            periodType={periodType}
            options={periodOptions(archive.periods, shownKey)}
            value={shownKey ?? ""}
            onChange={(key) => show({ periodKey: key })}
            hasMore={archive.hasMore}
            isLoadingMore={archive.isLoadingMore}
            loadMoreFailed={archive.loadMoreError !== null}
            onLoadMore={archive.loadMore}
          />
          <HofScopePicker
            categories={categories.categories}
            value={scope}
            onChange={(slug) => show({ scope: slug })}
          />
        </div>
      </div>

      {/* With a bad scope both requests fail, and the section below already says so. */}
      {listError && winners.data && (
        <div role="alert" className="flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
          <p>Couldn’t load every filter. {listError}</p>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => {
              if (archive.error) archive.retry();
              if (categories.error) categories.retry();
            }}
          >
            Try again
          </Button>
        </div>
      )}

      <TabsContent value={periodType} className="min-w-0">
        <HallOfFameSection
          periodType={periodType}
          periodKey={periodKey}
          page={winners.data}
          isLoading={winners.isLoading}
          error={winners.error}
          errorCode={winners.errorCode}
          onRetry={winners.retry}
          previousKey={previousKey}
          onPeriodChange={(key) => show({ periodKey: key })}
          onAllCategories={() => show({ scope: ALL_SCOPES })}
          onSharded={recordShard}
        />
      </TabsContent>
    </Tabs>
  );
}
