import { Clock, X } from "lucide-react";
import { Button } from "@/components/ui/button";

interface RecentSearchesProps {
  items: string[];
  onSelect: (term: string) => void;
  onRemove: (term: string) => void;
  onClear: () => void;
}

/** Instagram-style recent search list shown before typing. */
export function RecentSearches({ items, onSelect, onRemove, onClear }: RecentSearchesProps) {
  if (items.length === 0) return null;

  return (
    <section aria-labelledby="recent-searches-heading" className="flex flex-col gap-1">
      <div className="flex items-center justify-between gap-2 pb-1">
        <h2
          id="recent-searches-heading"
          className="font-heading text-sm font-bold text-foreground"
        >
          Recent
        </h2>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onClick={onClear}
          className="h-7 rounded-[6px] px-2 text-xs font-semibold text-primary hover:text-primary"
        >
          Clear all
        </Button>
      </div>
      <ul className="divide-y divide-border/30">
        {items.map((term) => (
          <li key={term} className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => onSelect(term)}
              className="flex min-w-0 flex-1 cursor-pointer items-center gap-3 py-2.5 text-left transition-colors hover:text-primary"
            >
              <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-secondary/70 text-muted-foreground">
                <Clock aria-hidden="true" className="size-4" />
              </span>
              <span className="truncate text-sm font-medium text-foreground">{term}</span>
            </button>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label={`Remove ${term} from recent searches`}
              onClick={() => onRemove(term)}
              className="size-8 shrink-0 rounded-full text-muted-foreground hover:text-foreground"
            >
              <X aria-hidden="true" className="size-3.5" />
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}
