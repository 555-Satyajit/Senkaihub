import { FileText, Users } from "lucide-react";

interface SearchPendingTabProps {
  kind: "posts" | "people";
  query: string;
}

/** Honest placeholder for search tabs whose backend endpoint is not built yet. */
export function SearchPendingTab({ kind, query }: SearchPendingTabProps) {
  const isPosts = kind === "posts";
  const Icon = isPosts ? FileText : Users;
  const label = isPosts ? "Post search" : "People search";

  return (
    <div className="flex flex-col items-center gap-2 py-12 text-center">
      <Icon aria-hidden="true" className="size-6 text-muted-foreground/70" />
      <p className="font-heading text-base font-bold text-foreground">{label} is coming soon</p>
      <p className="max-w-xs text-sm text-muted-foreground">
        {query
          ? `Once the backend adds ${kind} search, matches for "${query}" will appear here.`
          : `Search for ${kind} will be available once the backend endpoint is added.`}
      </p>
    </div>
  );
}
