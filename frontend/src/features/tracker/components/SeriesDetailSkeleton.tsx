/** Dedicated loading skeleton matching the /chronicles/[id] series detail layout. */
export function SeriesDetailSkeleton() {
  return (
    <div aria-hidden="true" className="mx-auto flex w-full max-w-5xl flex-col gap-6 pb-8">
      <div className="h-4 w-36 animate-pulse rounded-[6px] bg-secondary/50" />

      {/* Hero Banner + Overlapping Poster */}
      <div className="overflow-hidden rounded-[16px] border border-border/50 bg-card">
        <div className="h-40 w-full animate-pulse bg-secondary/50 sm:h-56" />
        <div className="-mt-16 flex flex-col gap-4 px-4 pb-5 sm:-mt-20 sm:flex-row sm:items-end sm:gap-6 sm:px-6">
          <div className="h-44 w-32 shrink-0 animate-pulse rounded-[12px] border border-border/60 bg-secondary sm:h-52 sm:w-36" />
          <div className="flex flex-1 flex-col gap-2.5">
            <div className="flex gap-2">
              <div className="h-5 w-16 animate-pulse rounded-[6px] bg-secondary/60" />
              <div className="h-5 w-20 animate-pulse rounded-[6px] bg-secondary/50" />
              <div className="h-5 w-24 animate-pulse rounded-[6px] bg-secondary/40" />
            </div>
            <div className="h-8 w-3/4 max-w-md animate-pulse rounded-[8px] bg-secondary/60" />
            <div className="h-4 w-44 animate-pulse rounded-[6px] bg-secondary/40" />
            <div className="flex gap-2 pt-1">
              <div className="h-9 w-32 animate-pulse rounded-[8px] bg-secondary/60" />
              <div className="h-9 w-24 animate-pulse rounded-[8px] bg-secondary/45" />
            </div>
          </div>
        </div>
      </div>

      {/* Genre Pills */}
      <div className="flex flex-wrap gap-1.5">
        {Array.from({ length: 5 }, (_, index) => (
          <div
            key={index}
            className="h-7 w-20 animate-pulse rounded-[8px] bg-secondary/45"
          />
        ))}
      </div>

      {/* Synopsis Lines */}
      <div className="space-y-2.5 border-t border-border/50 pt-5">
        <div className="h-4 w-24 animate-pulse rounded-[6px] bg-secondary/50" />
        <div className="h-3.5 w-full max-w-3xl animate-pulse rounded-[6px] bg-secondary/40" />
        <div className="h-3.5 w-11/12 max-w-2xl animate-pulse rounded-[6px] bg-secondary/40" />
        <div className="h-3.5 w-3/4 max-w-xl animate-pulse rounded-[6px] bg-secondary/35" />
      </div>

      {/* Episodes / Chapters Dropdown Skeleton */}
      <div className="h-12 w-full animate-pulse rounded-[12px] border border-border/40 bg-secondary/35" />
    </div>
  );
}
