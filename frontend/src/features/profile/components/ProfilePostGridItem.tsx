"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import { MessageCircle, Eye } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PostItem } from "@/features/feed/model/feed-types";
import { SoulShardIcon } from "@/components/icons/soul-shard-icon";

interface ProfilePostGridItemProps {
  post: PostItem;
  onSelectPost?: (post: PostItem) => void;
}

export function ProfilePostGridItem({ post, onSelectPost }: ProfilePostGridItemProps) {
  const router = useRouter();

  const handleClick = () => {
    if (onSelectPost) {
      onSelectPost(post);
    } else {
      router.push(`/post/${post.id}`);
    }
  };

  return (
    <Button
      type="button"
      onClick={handleClick}
      aria-label={`View post: ${post.animeTitle} - ${post.caption}`}
      className="group relative aspect-square w-full h-auto p-0 rounded-sm sm:rounded-[18px] overflow-hidden bg-card border border-border/30 sm:border-border/40 hover:border-primary/60 transition-all duration-300 shadow-sm sm:shadow-md select-none cursor-pointer focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-background"
    >
      {/* Background Media */}
      {post.thumbnailUrl?.trim() || post.imageUrl?.trim() ? (
        <Image
          src={post.thumbnailUrl?.trim() || post.imageUrl}
          alt={post.title || post.caption || "Post media"}
          fill
          placeholder={post.blurDataUrl ? "blur" : "empty"}
          blurDataURL={post.blurDataUrl || undefined}
          unoptimized
          sizes="(max-width: 640px) 50vw, (max-width: 1024px) 33vw, 25vw"
          className="object-cover group-hover:scale-105 transition-transform duration-300"
        />
      ) : (
        <div className="absolute inset-0 flex flex-col justify-center items-center p-4 text-center bg-secondary/40 gap-1.5">
          {post.poll && (
            <span className="text-[10px] font-semibold uppercase tracking-wider text-primary">
              Poll
            </span>
          )}
          <span className="text-xs sm:text-sm font-semibold text-foreground line-clamp-2">
            {post.title || post.caption || "Post"}
          </span>
        </div>
      )}

      {/* Hover Overlay: Dark Glass with Soul Shards and Comments */}
      <div className="absolute inset-0 bg-black/60 backdrop-blur-[2px] opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100 transition-opacity duration-200 flex flex-col justify-between p-3.5 z-20 pointer-events-none">
        {/* Top meta */}
        <span className="text-[11px] font-semibold text-white/80 truncate w-full text-left">
          {post.animeTitle}
        </span>

        {/* Center Stats (Soul Shards + Comments) */}
        <div className="flex items-center justify-center gap-5 text-white">
          <div className="flex items-center gap-1.5 font-bold text-xs sm:text-sm">
            <SoulShardIcon filled className="w-4 h-4 text-primary animate-pulse" />
            <span>{post.likesCount.toLocaleString()}</span>
          </div>

          <div className="flex items-center gap-1.5 font-bold text-xs sm:text-sm">
            <MessageCircle className="w-4 h-4 fill-white/20 text-white" />
            <span>{post.commentsCount}</span>
          </div>
        </div>

        {/* Bottom Views */}
        <div className="flex items-center justify-between text-[10px] text-white/70 w-full">
          <span className="truncate max-w-[140px] text-left">{post.caption}</span>
          <div className="flex items-center gap-1 shrink-0">
            <Eye className="w-3 h-3" />
            <span>{post.viewsCount}</span>
          </div>
        </div>
      </div>
    </Button>
  );
}
