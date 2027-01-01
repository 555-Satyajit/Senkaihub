"use client";

import Link from "next/link";
import { Swords } from "lucide-react";
import { Button } from "@/components/ui/button";
import { FeatureGate } from "@/features/flags/components/FeatureGate";
import { ClanCard } from "../components/ClanCard";
import { ClanDirectoryFilters } from "../components/ClanDirectoryFilters";
import { CLAN_GRID } from "../components/ClanDirectorySkeleton";
import { ClanResults } from "../components/ClanResults";
import { useClans, useMyClan } from "../hooks/use-clans";
import { useDirectoryFilters } from "../hooks/use-directory-filters";
import { clanErrorMessage } from "../model/clan-errors";
import { hasDirectoryFilters } from "../model/directory-filters";
import { CreateClanButtonContainer } from "./CreateClanButtonContainer";

export function ClanDirectoryContainer() {
  const { filters, text, search, change, clear } = useDirectoryFilters();
  const directory = useClans(filters);
  const mine = useMyClan();

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-black tracking-tight text-foreground sm:text-3xl">
            Clans
          </h1>
          <p className="mt-0.5 text-sm text-muted-foreground">Find your people, or bring them together.</p>
        </div>
        <div className="flex flex-wrap gap-2">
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
        <section aria-labelledby="your-clan" className="flex flex-col gap-3">
          <h2 id="your-clan" className="font-heading text-lg font-bold text-foreground">
            Your clan
          </h2>
          <div className={CLAN_GRID}>
            <ClanCard clan={mine.clan} />
          </div>
        </section>
      )}

      <section aria-labelledby="all-clans" className="flex min-w-0 flex-col gap-4">
        <h2 id="all-clans" className={mine.clan ? "font-heading text-lg font-bold text-foreground" : "sr-only"}>
          All clans
        </h2>
        <ClanDirectoryFilters filters={filters} text={text} onSearch={search} onChange={change} />
        <ClanResults
          clans={directory.clans}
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
    </div>
  );
}
