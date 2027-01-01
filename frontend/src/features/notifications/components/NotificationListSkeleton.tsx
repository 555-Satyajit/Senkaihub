import { Skeleton } from "@/components/ui/skeleton";

export function NotificationListSkeleton() {
  return (
    <div role="status" aria-label="Loading notifications" className="flex flex-col gap-5 px-4 py-4">
      {[0, 1, 2, 3].map((row) => (
        <div key={row} className="flex items-center gap-3.5">
          <Skeleton className="size-10 rounded-full" />
          <div className="flex flex-1 flex-col gap-2">
            <Skeleton className="h-3.5 w-3/4" />
            <Skeleton className="h-3 w-16" />
          </div>
        </div>
      ))}
    </div>
  );
}
