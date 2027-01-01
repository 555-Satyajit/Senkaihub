import Link from "next/link";
import { ChevronRight } from "lucide-react";
import { ClanCrest } from "@/features/clans";
import type { ClanSearchResult } from "../api/search-api";

interface SearchClanRowProps {
  clan: ClanSearchResult;
  onNavigate?: () => void;
}

/** One borderless clan result row for /search and the desktop quick dropdown. */
export function SearchClanRow({ clan, onNavigate }: SearchClanRowProps) {
  const metaParts = [`${clan.member_count} / ${clan.max_members} members`];
  if (clan.season_rank !== null && clan.season_rank !== undefined) {
    metaParts.push(`#${clan.season_rank}`);
  }

  return (
    <Link
      href={`/clan/${clan.slug}`}
      onClick={onNavigate}
      className="flex min-w-0 items-center gap-3 px-1 py-2.5 transition-colors hover:bg-secondary/30"
    >
      <ClanCrest
        clan={clan}
        size={40}
        className="size-10 rounded-[10px] border border-border/40 text-xs"
      />
      <div className="min-w-0 flex-1">
        <p className="truncate font-heading text-sm font-bold text-foreground">
          {clan.name}{" "}
          <span className="font-sans text-xs font-medium text-muted-foreground">[{clan.tag}]</span>
        </p>
        <p className="truncate text-xs text-muted-foreground tabular-nums">
          {metaParts.join(" · ")}
        </p>
      </div>
      <ChevronRight aria-hidden="true" className="size-4 shrink-0 text-muted-foreground/70" />
    </Link>
  );
}
