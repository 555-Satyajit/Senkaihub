import { Skeleton } from "@/components/ui/skeleton";

export const CLAN_GRID = "grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3";

export function ClanDirectorySkeleton() {
  return (
    <div role="status" aria-label="Loading clans" className={CLAN_GRID}>
      {Array.from({ length: 6 }, (_, index) => (
        <Skeleton key={index} className="h-60 rounded-lg" />
      ))}
    </div>
  );
}
