"use client";

import { useState } from "react";
import Link from "next/link";
import { Swords } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { FeatureGate } from "@/features/flags/components/FeatureGate";
import { ClanCard } from "../components/ClanCard";
import { ClanDirectoryFilters } from "../components/ClanDirectoryFilters";
import { ClanDirectoryRail } from "../components/ClanDirectoryRail";
import { ClanResults } from "../components/ClanResults";
import { useClanFocuses } from "../hooks/use-clan-focuses";
import { useClans, useMyClan } from "../hooks/use-clans";
import { useDirectoryFilters } from "../hooks/use-directory-filters";
import { clanErrorMessage } from "../model/clan-errors";
import { hasDirectoryFilters } from "../model/directory-filters";
import { CreateClanButtonContainer } from "./CreateClanButtonContainer";

type MobileTab = "all" | "yours";

export function ClanDirectoryContainer() {
  const { filters, text, search, change, clear } = useDirectoryFilters();
  const directory = useClans(filters);
  const mine = useMyClan();
  const focuses = useClanFocuses();
  const [mobileTab, setMobileTab] = useState<MobileTab>("all");

  const activeMobileTab: MobileTab = mine.clan ? mobileTab : "all";

  return (
    <div className="flex min-w-0 flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="font-heading text-2xl font-black tracking-tight text-foreground sm:text-3xl">
          Clans
        </h1>
        <div className="flex flex-wrap items-center gap-2">
          {activeMobileTab === "all" && (
            <ClanDirectoryFilters
              filters={filters}
              focuses={focuses}
              text={text}
              onSearch={search}
              onChange={change}
              onClear={clear}
            />
          )}
          <FeatureGate flag="clans.wars">
            <Button variant="outline" nativeButton={false} render={<Link href="/wars" />}>
              <Swords aria-hidden="true" />
              Clan wars
            </Button>
          </FeatureGate>
          <CreateClanButtonContainer />
        </div>
      </div>

      {mine.clan && (
        <Tabs
          value={activeMobileTab}
          onValueChange={(next) => setMobileTab(next as MobileTab)}
          className="lg:hidden"
        >
          <TabsList variant="line" aria-label="Clan views" className="w-full justify-start border-b border-border/60">
            <TabsTrigger value="all" className="flex-none px-3">
              All clans
            </TabsTrigger>
            <TabsTrigger value="yours" className="flex-none px-3">
              Your clan
            </TabsTrigger>
          </TabsList>
        </Tabs>
      )}

      {activeMobileTab === "yours" && mine.clan ? (
        <div className="max-w-md lg:hidden">
          <ClanCard clan={mine.clan} myClanSlug={mine.clan.slug} />
        </div>
      ) : null}

      <div
        className={`lg:grid lg:grid-cols-[minmax(0,1fr)_224px] lg:items-start lg:gap-7 ${
          activeMobileTab === "yours" ? "hidden lg:grid" : ""
        }`}
      >
        <section aria-label="All clans" className="min-w-0">
          <ClanResults
            clans={directory.clans}
            myClanSlug={mine.clan?.slug ?? null}
            isLoading={directory.isLoading}
            isUpdating={directory.isUpdating}
            isLoadingMore={directory.isLoadingMore}
            hasMore={directory.hasMore}
            error={directory.error ? clanErrorMessage(directory.error) : null}
            loadMoreError={
              directory.loadMoreError ? clanErrorMessage(directory.loadMoreError) : null
            }
            onRetry={directory.retry}
            onLoadMore={directory.loadMore}
            isFiltered={hasDirectoryFilters(filters)}
            onClearFilters={clear}
          />
        </section>

        <ClanDirectoryRail
          myClan={mine.clan}
          filters={filters}
          focuses={focuses}
          onChange={change}
        />
      </div>
    </div>
  );
}
