"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { Compass, ImageOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { PostItem } from "@/features/feed";

function ExploreTile({ post }: { post: PostItem }) {
  const [failed, setFailed] = useState(false);

  return (
    <Link
      href={`/post/${post.id}`}
      aria-label={post.title || "Open post"}
      className="group relative flex aspect-square items-center justify-center overflow-hidden bg-secondary/40 sm:rounded-[8px]"
    >
      {failed ? (
        <ImageOff aria-hidden="true" className="size-6 text-muted-foreground/50" />
      ) : (
        <Image
          src={post.imageUrl!}
          alt={post.title || ""}
          fill
          sizes="(min-width: 1024px) 240px, (min-width: 768px) 280px, 33vw"
          onError={() => setFailed(true)}
          className="object-cover transition-transform duration-300 group-hover:scale-105"
        />
      )}
    </Link>
  );
}

interface SearchExploreGridProps {
  posts: PostItem[];
  isLoading: boolean;
  error: string | null;
  onRetry: () => void;
}

/** Instagram-style square artwork grid shown on /search before typing. */
export function SearchExploreGrid({ posts, isLoading, error, onRetry }: SearchExploreGridProps) {
  const imagePosts = posts.filter((post) => Boolean(post.imageUrl));

  return (
    <section aria-labelledby="explore-heading" className="flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <Compass aria-hidden="true" className="size-4 text-primary" />
        <h2 id="explore-heading" className="font-heading text-sm font-bold text-foreground">
          Explore
        </h2>
      </div>

      {isLoading && (
        <div
          role="status"
          aria-label="Loading explore posts"
          className="-mx-3 grid grid-cols-3 gap-0.5 sm:mx-0 sm:gap-2 lg:grid-cols-4"
        >
          {Array.from({ length: 12 }).map((_, index) => (
            <div
              key={index}
              className="aspect-square animate-pulse bg-secondary/50 motion-reduce:animate-none sm:rounded-[8px]"
            />
          ))}
        </div>
      )}

      {!isLoading && error && (
        <div className="flex flex-col items-start gap-2 border-t border-border/40 py-6">
          <p className="text-sm font-medium text-foreground">We couldn&apos;t load explore posts.</p>
          <p className="text-xs text-muted-foreground">{error}</p>
          <Button type="button" variant="outline" size="sm" onClick={onRetry} className="rounded-[8px]">
            Try again
          </Button>
        </div>
      )}

      {!isLoading && !error && imagePosts.length === 0 && (
        <p className="border-t border-border/40 py-8 text-center text-sm text-muted-foreground">
          No image posts to explore yet. Start typing above to search clans and series.
        </p>
      )}

      {!isLoading && !error && imagePosts.length > 0 && (
        <div className="-mx-3 grid grid-cols-3 gap-0.5 sm:mx-0 sm:gap-2 lg:grid-cols-4">
          {imagePosts.slice(0, 20).map((post) => (
            <ExploreTile key={post.id} post={post} />
          ))}
        </div>
      )}
    </section>
  );
}
