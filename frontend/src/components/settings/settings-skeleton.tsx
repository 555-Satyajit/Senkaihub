import { Skeleton } from "@/components/ui/skeleton";

export function SettingsSkeleton() {
  return (
    <div role="status" aria-label="Loading settings" className="flex flex-col gap-4">
      {[0, 1].map((card) => (
        <Skeleton key={card} className="h-32 w-full rounded-[14px]" />
      ))}
    </div>
  );
}
