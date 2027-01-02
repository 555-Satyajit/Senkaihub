import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { ClanFocusList } from "../hooks/use-clan-focuses";
import { ClanFocusProblem } from "./ClanFocusProblem";

interface ClanFocusFilterProps {
  list: ClanFocusList;
  /** The chosen tag's slug, or null for all of them. */
  value: string | null;
  onChange: (slug: string | null) => void;
  /** A column of plain buttons, or a row of pills that wraps. */
  layout: "column" | "pills";
}

/** One button for each focus tag, and one for all of them. */
export function ClanFocusFilter({ list, value, onChange, layout }: ClanFocusFilterProps) {
  const isColumn = layout === "column";
  const options = [
    { slug: null, name: "All" },
    ...list.focuses.map(({ slug, name }) => ({ slug, name })),
  ];
  return (
    <div className={isColumn ? "flex flex-col gap-1" : "flex flex-wrap gap-2"}>
      {options.map(({ slug, name }) => {
        const active = slug === value;
        return (
          <Button
            key={slug ?? ""}
            type="button"
            size="sm"
            variant={isColumn ? (active ? "secondary" : "ghost") : active ? "default" : "secondary"}
            aria-pressed={active}
            onClick={() => onChange(slug)}
            className={
              isColumn
                ? `w-full justify-start ${active ? "font-semibold text-foreground" : "text-muted-foreground"}`
                : "rounded-full"
            }
          >
            <span className="truncate">{name}</span>
          </Button>
        );
      })}
      {list.isLoading && (
        <>
          <p role="status" className="sr-only">
            Loading focus tags
          </p>
          {[0, 1, 2].map((n) => (
            <Skeleton key={n} className={isColumn ? "h-7 w-full" : "h-7 w-20 rounded-full"} />
          ))}
        </>
      )}
      {list.isError && <ClanFocusProblem onRetry={list.retry} />}
    </div>
  );
}
