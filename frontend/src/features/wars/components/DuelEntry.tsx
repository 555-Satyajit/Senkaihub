import Image from "next/image";
import Link from "next/link";
import { ImageOff, Trophy } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { WarResultEntry } from "../model/war";

const votesText = (votes: number) => `${votes} ${votes === 1 ? "vote" : "votes"}`;

function NoDrawing({ text }: { text: string }) {
  return (
    <div className="flex aspect-square flex-col items-center justify-center gap-2 rounded-lg bg-secondary/40 p-3 text-center text-xs text-muted-foreground">
      <ImageOff aria-hidden="true" className="size-5" />
      {text}
    </div>
  );
}

/** One side of a finished duel: the drawing, who made it and its votes. */
export function DuelEntry({ entry, isWinner }: { entry: WarResultEntry | null; isWinner: boolean }) {
  if (!entry) return <NoDrawing text="No drawing" />;
  const { artist, post } = entry;
  return (
    <div className="flex min-w-0 flex-col gap-2">
      {post ? (
        <Link
          href={`/post/${post.public_id}`}
          className={`relative block aspect-square overflow-hidden rounded-[10px] bg-secondary focus-visible:ring-3 focus-visible:ring-ring focus-visible:outline-none ${
            isWinner ? "ring-2 ring-accent" : ""
          }`}
        >
          <Image
            src={post.thumbnail_url || post.image_url}
            alt={post.is_spoiler ? "A drawing with spoilers" : post.title}
            fill
            sizes="(min-width: 1024px) 240px, 45vw"
            className={`object-cover ${post.is_spoiler ? "scale-110 blur-xl" : ""}`}
          />
        </Link>
      ) : (
        <NoDrawing text={entry.private_creator ? "This drawing is private" : "Drawing removed"} />
      )}
      <div className="flex min-w-0 flex-col gap-0.5 text-xs">
        {post && <p className="truncate font-semibold text-foreground">{post.title}</p>}
        <p className="truncate text-muted-foreground">
          {artist ? (
            <Link href={`/profile/${artist.username}`} className="hover:underline">
              {artist.display_name || artist.username}
            </Link>
          ) : entry.private_creator ? (
            "Private creator"
          ) : (
            "Deleted account"
          )}
        </p>
        <p className="flex flex-wrap items-center gap-2 text-foreground">
          {votesText(entry.votes)}
          {isWinner && (
            <Badge
              variant="outline"
              className="h-5 rounded-[6px] border-accent/50 bg-accent/10 px-1.5 text-[10px] font-semibold text-accent"
            >
              <Trophy aria-hidden="true" />
              Won
            </Badge>
          )}
        </p>
      </div>
    </div>
  );
}
