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
        <TableRow>
          <TableHead scope="col" className="w-10 px-1.5 sm:w-16 sm:px-3">
            <span aria-hidden="true">#</span>
            <span className="sr-only">Rank</span>
          </TableHead>
          <TableHead scope="col">Clan</TableHead>
          <TableHead scope="col" className={`w-10 sm:w-20 ${NUMBER}`}>
            <abbr title="Victory Points" className="no-underline">
              VP
            </abbr>
          </TableHead>
          <TableHead scope="col" className={`w-16 sm:w-28 ${NUMBER}`}>
            <abbr title="Wins, draws and losses" className="no-underline">
              W-D-L
            </abbr>
          </TableHead>
          <TableHead scope="col" className={`w-14 sm:w-28 ${NUMBER}`}>
            Duels<span className="sr-only sm:not-sr-only"> won</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((row) => {
          const isOwn = isOwnRow(row, mine);
          return (
            <TableRow
              key={row.rank}
              ref={isOwn ? ownRowRef : undefined}
              className={isOwn ? "bg-primary/15 hover:bg-primary/20" : ""}
            >
              <TableCell className="px-1.5 font-bold tabular-nums sm:px-3">{row.rank}</TableCell>
              <TableHead scope="row" className="h-auto py-2 font-semibold whitespace-normal">
                {row.clan ? (
                  <Link
                    href={`/clan/${row.clan.slug}`}
                    className="flex min-w-0 items-center gap-2 hover:underline"
                  >
                    <ClanCrest clan={row.clan} size={32} className="size-8 text-xs max-sm:hidden" />
                    <span className="min-w-0 break-words">{row.clan.name}</span>
                  </Link>
                ) : (
                  <span className="text-muted-foreground">Clan is gone</span>
                )}
                {isOwn && <span className="text-xs font-normal text-accent">Your clan</span>}
              </TableHead>
              <TableCell className={`font-bold ${NUMBER}`}>{row.vp}</TableCell>
              <TableCell className={NUMBER}>
                {row.wins}-{row.draws}-{row.losses}
              </TableCell>
              <TableCell className={NUMBER}>{row.duels_won}</TableCell>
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
    <p className="sticky bottom-[calc(5rem+env(safe-area-inset-bottom,0px))] z-10 flex items-center gap-3 rounded-lg border border-primary/50 bg-card px-3 py-2.5 text-sm text-foreground shadow-lg md:bottom-3">
      <span className="font-bold tabular-nums">
        <span className="sr-only">Your clan&apos;s rank: </span>
        {row.rank}
      </span>
      <span className="min-w-0 flex-1 truncate font-semibold">{row.clan?.name ?? "Your clan"}</span>
      <span className="font-bold tabular-nums">{row.vp} VP</span>
    </p>
  );
}
