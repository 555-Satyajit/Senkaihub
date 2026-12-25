import { Skeleton } from "@/components/ui/skeleton";
import { GALLERY_GRID } from "./gallery-grid";

const PIN_SHAPES = [
  "aspect-9/16",
  "aspect-3/4",
  "aspect-2/3",
  "aspect-4/5",
  "aspect-16/11",
  "aspect-square",
  "aspect-3/4",
  "aspect-9/16",
];

/** Placeholder pins: a full grid on first load, or a short row while more pages load. */
export function ApexGallerySkeleton({ count = PIN_SHAPES.length }: { count?: number }) {
  return (
    <div className={GALLERY_GRID} aria-hidden="true">
      {PIN_SHAPES.slice(0, count).map((shape, index) => (
        <div key={index} className="mb-4 flex break-inside-avoid flex-col gap-2">
          <Skeleton className={`w-full rounded-lg ${shape}`} />
          <Skeleton className="h-3.5 w-3/4 rounded-md" />
          <div className="flex items-center gap-1.5">
            <Skeleton className="size-5 rounded-full" />
            <Skeleton className="h-3 w-16 rounded-sm" />
          </div>
        </div>
      ))}
    </div>
  );
}
