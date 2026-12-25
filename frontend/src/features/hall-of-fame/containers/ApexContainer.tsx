"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Palette, Trophy } from "lucide-react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ArtGallerySection } from "../components/ArtGallerySection";
import { HallOfFameSection } from "../components/HallOfFameSection";
import { useApexGallery } from "../hooks/useApexGallery";
import { useGalleryCategories } from "../hooks/useGalleryCategories";
import { apexTabHref, parseApexTab } from "../model/apex-tabs";
import type { ApexLane, ApexTimeframe } from "../model/apex-types";

const TIMEFRAMES: { value: ApexTimeframe; label: string }[] = [
  { value: "daily", label: "Daily" },
  { value: "weekly", label: "Weekly" },
  { value: "monthly", label: "Monthly" },
];

export function ApexContainer() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const mainTab = parseApexTab(searchParams.get("tab"));

  const [category, setCategory] = useState("all");
  const [lane, setLane] = useState<ApexLane>("trending");
  const [timeframe, setTimeframe] = useState<ApexTimeframe>("weekly");

  const galleryOpen = mainTab === "gallery";
  const gallery = useApexGallery({ category, lane, enabled: galleryOpen });
  const galleryCategories = useGalleryCategories({ enabled: galleryOpen });

  return (
    <Tabs
      value={mainTab}
      onValueChange={(tab) =>
        router.replace(apexTabHref(parseApexTab(tab), searchParams.toString()), { scroll: false })
      }
      className="w-full gap-6"
    >
      <div className="flex flex-col justify-between gap-4 border-b border-border/40 pb-3 sm:flex-row sm:items-center">
        <div>
          <h1 className="font-heading text-2xl font-black tracking-tight text-foreground sm:text-3xl">
            The Apex
          </h1>
          <p className="mt-0.5 text-xs text-muted-foreground sm:text-sm">
            The pinnacle of SenkaiHub — explore community art or inspect seasonal champions.
          </p>
        </div>

        <TabsList aria-label="The Apex" className="group-data-horizontal/tabs:h-10">
          <TabsTrigger value="gallery" className="px-4 font-bold">
            <Palette aria-hidden="true" />
            Art Gallery
          </TabsTrigger>
          <TabsTrigger value="hall-of-fame" className="px-4 font-bold">
            <Trophy aria-hidden="true" />
            Hall of Fame
          </TabsTrigger>
        </TabsList>
      </div>

      <TabsContent value="gallery" className="min-w-0">
        <ArtGallerySection
          items={gallery.items}
          spotlight={gallery.spotlight}
          categories={galleryCategories.categories}
          category={category}
          onCategoryChange={setCategory}
          lane={lane}
          onLaneChange={setLane}
          isLoading={gallery.isLoading}
          isLoadingMore={gallery.isLoadingMore}
          hasMore={gallery.hasMore}
          sentinelRef={gallery.sentinelRef}
          error={gallery.error}
          loadMoreError={gallery.loadMoreError}
          onRetry={gallery.retry}
          categoriesError={galleryCategories.error}
          onRetryCategories={galleryCategories.retry}
          onSharded={gallery.recordShard}
        />
      </TabsContent>

      {/* Still on sample data until #35. */}
      <TabsContent value="hall-of-fame" className="flex min-w-0 flex-col gap-6">
        <Tabs value={timeframe} onValueChange={(value) => setTimeframe(value as ApexTimeframe)}>
          <TabsList aria-label="Timeframe">
            {TIMEFRAMES.map(({ value, label }) => (
              <TabsTrigger key={value} value={value} className="px-3.5 text-xs font-bold">
                {label}
              </TabsTrigger>
            ))}
          </TabsList>
        </Tabs>
        <HallOfFameSection timeframe={timeframe} />
      </TabsContent>
    </Tabs>
  );
}
