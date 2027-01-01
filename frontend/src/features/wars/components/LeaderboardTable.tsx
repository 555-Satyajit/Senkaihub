import type { Ref } from "react";
import Link from "next/link";
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { ClanCrest } from "@/features/clans";
import { isOwnRow } from "../model/leaderboard";
import type { WarStanding } from "../model/war";

const NUMBER = "px-1.5 text-right tabular-nums sm:px-3";

interface LeaderboardTableProps {
  season: number;
  items: WarStanding[];
  mine: WarStanding | null;
  /** On the viewer's own row, to know whether it can be seen. */
  ownRowRef: Ref<HTMLTableRowElement>;
}

/** A season's standings. Fits a phone without scrolling sideways. */
export function LeaderboardTable({ season, items, mine, ownRowRef }: LeaderboardTableProps) {
  return (
    <Table className="table-fixed">
      <TableCaption className="sr-only">Clan standings in season {season}</TableCaption>
      <TableHeader>
        <TableRow className="border-border/50 hover:bg-transparent">
          <TableHead scope="col" className="w-9 px-1.5 text-xs sm:w-14 sm:px-3">
            <span aria-hidden="true">#</span>
            <span className="sr-only">Rank</span>
          </TableHead>
          <TableHead scope="col" className="px-1.5 text-xs sm:px-3">
            Clan
          </TableHead>
          <TableHead scope="col" className={`w-11 text-xs sm:w-20 ${NUMBER}`}>
            <abbr title="Victory Points" className="no-underline">
              VP
            </abbr>
          </TableHead>
          <TableHead scope="col" className={`w-16 text-xs sm:w-28 ${NUMBER}`}>
            <abbr title="Wins, draws and losses" className="no-underline">
              W-D-L
            </abbr>
          </TableHead>
          <TableHead scope="col" className={`w-12 text-xs sm:w-24 ${NUMBER}`}>
            Duels<span className="sr-only sm:not-sr-only"> won</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((row) => {
          const isOwn = isOwnRow(row, mine);
          const rankTone =
            row.rank === 1
              ? "text-accent"
              : row.rank <= 3
                ? "text-foreground"
                : "text-muted-foreground";
          return (
            <TableRow
              key={row.rank}
              ref={isOwn ? ownRowRef : undefined}
              className={`border-border/40 ${
                isOwn ? "bg-primary/10 hover:bg-primary/15" : "hover:bg-secondary/20"
              }`}
            >
              <TableCell
                className={`px-1.5 font-heading text-sm font-black tabular-nums sm:px-3 ${rankTone}`}
              >
                {row.rank}
              </TableCell>
              <TableHead
                scope="row"
                className="h-auto px-1.5 py-2.5 font-semibold whitespace-normal sm:px-3"
              >
                {row.clan ? (
                  <Link
                    href={`/clan/${row.clan.slug}`}
                    className="flex min-w-0 items-center gap-2.5 hover:underline"
                  >
                    <ClanCrest
                      clan={row.clan}
                      size={32}
                      className="size-7 rounded-[7px] border border-border/40 text-[10px] sm:size-8 sm:rounded-[8px] sm:text-xs"
                    />
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-semibold text-foreground">
                        {row.clan.name}
                      </span>
                      {isOwn && (
                        <span className="block text-[11px] font-medium text-accent">Your clan</span>
                      )}
                    </span>
                  </Link>
                ) : (
                  <span className="text-muted-foreground">Clan is gone</span>
                )}
              </TableHead>
              <TableCell className={`font-bold text-foreground ${NUMBER}`}>{row.vp}</TableCell>
              <TableCell className={`text-muted-foreground ${NUMBER}`}>
                {row.wins}-{row.draws}-{row.losses}
              </TableCell>
              <TableCell className={`text-muted-foreground ${NUMBER}`}>{row.duels_won}</TableCell>
            </TableRow>
          );
        })}
      </TableBody>
    </Table>
  );
}

/** The viewer's clan, kept at the bottom of the screen while its own row is out of sight. */
export function PinnedStanding({ row }: { row: WarStanding }) {
  return (
    <p className="sticky bottom-[calc(5rem+env(safe-area-inset-bottom,0px))] z-10 flex items-center gap-3 rounded-[10px] border border-primary/50 bg-card/95 px-3.5 py-2.5 text-sm text-foreground shadow-lg backdrop-blur-sm md:bottom-3">
      <span className="font-heading font-black text-accent tabular-nums">
        <span className="sr-only">Your clan&apos;s rank: </span>
        {row.rank}
      </span>
      <span className="min-w-0 flex-1 truncate font-semibold">{row.clan?.name ?? "Your clan"}</span>
      <span className="font-bold tabular-nums">{row.vp} VP</span>
    </p>
  );
}
