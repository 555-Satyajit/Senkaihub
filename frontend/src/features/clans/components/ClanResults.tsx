import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ClanCardData } from "../model/clan";
import { ClanCard } from "./ClanCard";
import { CLAN_GRID, ClanDirectorySkeleton } from "./ClanDirectorySkeleton";
import { ClanMessage } from "./ClanMessage";

interface ClanResultsProps {
  clans: ClanCardData[];
  /** The viewer's own clan slug, when they belong to one. */
  myClanSlug?: string | null;
  isLoading: boolean;
  /** Showing the last results while a new search loads. */
  isUpdating: boolean;
  isLoadingMore: boolean;
  hasMore: boolean;
  /** Set when the first page failed. */
  error: string | null;
  loadMoreError: string | null;
  onRetry: () => void;
  onLoadMore: () => void;
  isFiltered: boolean;
  onClearFilters: () => void;
}

export function ClanResults({
  clans,
  myClanSlug,
  isLoading,
  isUpdating,
  isLoadingMore,
  hasMore,
  error,
  loadMoreError,
  onRetry,
  onLoadMore,
  isFiltered,
  onClearFilters,
}: ClanResultsProps) {
  if (isLoading) return <ClanDirectorySkeleton />;
  if (error) return <ClanMessage title="We couldn't load the clans" text={error} onRetry={onRetry} />;
  if (clans.length === 0) {
    return isFiltered ? (
      <ClanMessage
        title="No clans match"
        text="Try another name, tag or focus."
        action={
          <Button type="button" variant="outline" onClick={onClearFilters}>
            Clear search
          </Button>
        }
      />
    ) : (
      <ClanMessage title="No clans yet" text="Nobody has founded a clan so far." />
    );
  }
  return (
    <div className="flex flex-col gap-6">
      <ul aria-busy={isUpdating} className={`${CLAN_GRID} ${isUpdating ? "opacity-60" : ""}`}>
        {clans.map((clan) => (
          <li key={clan.slug} className="min-w-0">
            <ClanCard clan={clan} myClanSlug={myClanSlug} />
          </li>
        ))}
      </ul>
      {hasMore && (
        <div className="flex flex-col items-center gap-2">
          {loadMoreError && (
            <p role="alert" className="text-sm text-muted-foreground">
              {loadMoreError}
            </p>
          )}
          <Button type="button" variant="outline" disabled={isLoadingMore} onClick={onLoadMore}>
            {isLoadingMore && <Loader2 aria-hidden="true" className="animate-spin" />}
            {isLoadingMore ? "Loading…" : "Load more"}
          </Button>
        </div>
      )}
    </div>
  );
}
