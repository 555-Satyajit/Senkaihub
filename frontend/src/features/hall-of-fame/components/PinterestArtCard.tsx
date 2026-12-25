"use client";

import Image from "next/image";
import Link from "next/link";
import { MessageCircle, ShieldAlert } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SoulShardIcon } from "@/components/icons/soul-shard-icon";
import { usePostActions, type PostItem, type PostShardResult } from "@/features/feed";

interface PinterestArtCardProps {
  post: PostItem;
  onSharded?: (postId: string, result: PostShardResult) => void;
}

/**
 * One gallery pin. The title's link is stretched over the whole card; the author link and the
 * shard button sit above it, so no interactive element is nested in another.
 */
export function PinterestArtCard({ post, onSharded }: PinterestArtCardProps) {
  const { sharded, shardsCount, isAnimating, toggleShard } = usePostActions(post, { onSharded });
  const title = post.title || "Untitled artwork";

  return (
    <article className="group/pin relative mb-4 flex break-inside-avoid flex-col gap-2">
      <div className="relative overflow-hidden rounded-lg bg-secondary">
        {/* The API has no dimensions, so width and height only reserve space until it loads. */}
        <Image
          src={post.thumbnailUrl || post.imageUrl}
          alt={title}
          width={480}
          height={600}
          placeholder={post.blurDataUrl ? "blur" : "empty"}
          blurDataURL={post.blurDataUrl || undefined}
          unoptimized
          className={`h-auto max-h-[75vh] w-full object-cover transition duration-300 group-hover/pin:brightness-90 ${
            post.spoilerSafeFor ? "scale-110 blur-xl" : ""
          }`}
        />
        {post.spoilerSafeFor && (
          <Badge
            variant="outline"
            className="absolute top-2 left-2 max-w-[calc(100%-1rem)] gap-1 border-accent/40 bg-background/80 text-accent"
          >
            <ShieldAlert aria-hidden="true" />
            <span className="truncate">Spoiler: {post.spoilerSafeFor}</span>
          </Badge>
        )}
        {isAnimating && (
          <span
            className="pointer-events-none absolute inset-0 flex items-center justify-center"
            aria-hidden="true"
          >
            <SoulShardIcon filled className="size-20 animate-shard-pop text-primary" />
          </span>
        )}
      </div>

      <h3 className="line-clamp-2 px-1 font-heading text-xs leading-snug font-bold text-foreground sm:text-sm">
        <Link
          href={`/post/${post.id}`}
          className="after:absolute after:inset-0 after:rounded-lg group-hover/pin:underline focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-ring"
        >
          {title}
        </Link>
      </h3>

      <div className="flex flex-wrap items-center justify-between gap-x-2 px-1">
        <Link
          href={`/profile/${post.author.username}`}
          className="relative z-10 flex min-w-0 items-center gap-1.5 rounded-sm py-1 text-xs text-muted-foreground hover:text-foreground hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        >
          <Avatar className="size-5">
            <AvatarImage src={post.author.avatar || undefined} alt="" />
            <AvatarFallback className="text-xs">{post.author.name.charAt(0)}</AvatarFallback>
          </Avatar>
          <span className="truncate">{post.author.name}</span>
        </Link>

        <div className="flex shrink-0 items-center gap-1 text-xs font-semibold text-muted-foreground">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={`${sharded ? "Remove Soul Shard" : "Ignite Soul Shard"}, ${shardsCount}`}
            aria-pressed={sharded}
            onClick={(event) => {
              event.stopPropagation();
              void toggleShard();
            }}
            className={`relative z-10 px-1.5 ${sharded ? "text-primary" : "hover:text-primary"}`}
          >
            <SoulShardIcon filled={sharded} className={isAnimating ? "animate-shard-pop" : ""} />
            {shardsCount.toLocaleString()}
          </Button>
          <span className="flex items-center gap-1 pr-1">
            <MessageCircle aria-hidden="true" className="size-3.5" />
            {post.commentsCount.toLocaleString()}
            <span className="sr-only">comments</span>
          </span>
        </div>
      </div>
    </article>
  );
}
