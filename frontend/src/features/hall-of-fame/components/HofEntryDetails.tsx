"use client";

import Link from "next/link";
import { MessageCircle, UserRound } from "lucide-react";
import { SoulShardIcon } from "@/components/icons/soul-shard-icon";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { usePostActions, type PostItem, type PostShardResult } from "@/features/feed";
import type { HallOfFameEntry } from "../model/apex-types";
import type { HofCard } from "../model/hof-entry";

export type OnHofSharded = (postId: string, result: PostShardResult) => void;

/** The title, linked over its whole `relative` card while the post still exists. */
export function HofTitle({ card }: { card: HofCard }) {
  return (
    <h3 className="line-clamp-2 font-heading text-sm leading-snug font-bold break-words text-foreground">
      {card.postHref ? (
        <Link
          href={card.postHref}
          className="after:absolute after:inset-0 after:rounded-lg hover:underline focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-ring focus-visible:after:ring-inset"
        >
          {card.title}
        </Link>
      ) : (
        card.title
      )}
    </h3>
  );
}

export function HofAuthor({ card }: { card: HofCard }) {
  const content = (
    <>
      <Avatar className="size-5">
        <AvatarImage src={card.authorAvatar || undefined} alt="" />
        <AvatarFallback className="text-xs">
          {card.authorHref ? card.authorName.charAt(0) : <UserRound aria-hidden="true" className="size-3" />}
        </AvatarFallback>
      </Avatar>
      <span className="truncate">{card.authorName}</span>
    </>
  );
  const layout = "flex min-w-0 items-center gap-1.5 py-1 text-xs text-muted-foreground";
  if (!card.authorHref) return <span className={layout}>{content}</span>;
  return (
    <Link
      href={card.authorHref}
      className={`${layout} relative z-10 rounded-sm hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none`}
    >
      {content}
    </Link>
  );
}

/** What the entry won with. These numbers never change, unlike the shard button's. */
export function HofStats({ entry }: { entry: HallOfFameEntry }) {
  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs font-semibold text-foreground">
      <span className="flex items-center gap-1">
        <SoulShardIcon filled className="size-3.5 text-primary" />
        {entry.shards.toLocaleString()}
        <span className="font-normal text-muted-foreground">
          {entry.shards === 1 ? "shard" : "shards"}
        </span>
      </span>
      <span className="flex items-center gap-1">
        <MessageCircle aria-hidden="true" className="size-3.5 text-muted-foreground" />
        {entry.comments.toLocaleString()}
        <span className="font-normal text-muted-foreground">
          {entry.comments === 1 ? "comment" : "comments"}
        </span>
      </span>
    </p>
  );
}

function HofShardButton({ post, onSharded }: { post: PostItem; onSharded: OnHofSharded }) {
  const { sharded, shardsCount, isAnimating, toggleShard } = usePostActions(post, { onSharded });
  return (
    <Button
      type="button"
      variant="outline"
      size="sm"
      aria-pressed={sharded}
      aria-label={`${sharded ? "Remove Soul Shard" : "Ignite Soul Shard"}, ${shardsCount} in total`}
      onClick={() => void toggleShard()}
      className={`relative z-10 ${sharded ? "text-primary" : "hover:text-primary"}`}
    >
      <SoulShardIcon filled={sharded} className={isAnimating ? "animate-shard-pop" : ""} />
      {shardsCount.toLocaleString()}
    </Button>
  );
}

/** The shard button of a live post, or why there is none. */
export function HofAction({
  entry,
  onSharded,
}: {
  entry: HallOfFameEntry;
  onSharded: OnHofSharded;
}) {
  if (entry.post) return <HofShardButton post={entry.post} onSharded={onSharded} />;
  if (!entry.postRemoved) return null;
  return (
    <Badge variant="outline" className="text-muted-foreground">
      Post removed
    </Badge>
  );
}
