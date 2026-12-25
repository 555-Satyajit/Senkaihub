import { Skeleton } from "@/components/ui/skeleton";

export function HofSkeleton() {
  return (
    <div className="flex flex-col gap-6" aria-hidden="true">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-center">
        <Skeleton className="h-72 w-full rounded-xl sm:h-80 sm:max-w-64 sm:flex-1" />
        <Skeleton className="h-72 w-full rounded-xl sm:h-112 sm:max-w-80 sm:flex-1" />
        <Skeleton className="h-72 w-full rounded-xl sm:h-80 sm:max-w-64 sm:flex-1" />
      </div>
      <div className="flex flex-col gap-2">
        {[4, 5, 6].map((rank) => (
          <Skeleton key={rank} className="h-22 w-full rounded-xl" />
        ))}
      </div>
    </div>
  );
}
