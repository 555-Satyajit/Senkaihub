"use client";

import Link from "next/link";
import { Palette } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardAction, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { PostItem, PostShardResult } from "@/features/feed";
import type { ApexCategory, ApexLane, ApexSpotlight } from "../model/apex-types";
import { ApexGallerySkeleton } from "./ApexGallerySkeleton";
import { GalleryFilters } from "./GalleryFilters";
import { PinterestArtCard } from "./PinterestArtCard";
import { GALLERY_GRID } from "./gallery-grid";

interface ArtGallerySectionProps {
  items: PostItem[];
  spotlight: ApexSpotlight | null;
  categories: ApexCategory[];
  category: string;
  onCategoryChange: (category: string) => void;
  lane: ApexLane;
  onLaneChange: (lane: ApexLane) => void;
  isLoading: boolean;
  isLoadingMore: boolean;
  hasMore: boolean;
  sentinelRef: (element: HTMLElement | null) => void;
  /** The first page failed. */
  error: string | null;
  /** A later page failed; the loaded items stay. */
  loadMoreError: string | null;
  onRetry: () => void;
  /** The category list failed; "All" still works. */
  categoriesError: string | null;
  onRetryCategories: () => void;
  onSharded: (postId: string, result: PostShardResult) => void;
}

function RetryMessage({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-3 px-4 py-8 text-center">
      <p className="text-sm text-muted-foreground">{message}</p>
      <Button type="button" variant="outline" size="sm" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}

function SpotlightCard({
  spotlight,
  isSelected,
  onSelect,
}: {
  spotlight: ApexSpotlight;
  isSelected: boolean;
  onSelect: () => void;
}) {
  return (
    <Card className="ring-accent/40">
      <CardHeader>
        <CardTitle>Category of the Week · {spotlight.category.name}</CardTitle>
        {spotlight.headline && <CardDescription>{spotlight.headline}</CardDescription>}
        {!isSelected && (
          <CardAction>
            <Button type="button" variant="outline" size="sm" onClick={onSelect}>
              Explore<span className="sr-only"> {spotlight.category.name}</span>
            </Button>
          </CardAction>
        )}
      </CardHeader>
    </Card>
  );
}

function EmptyGallery() {
  return (
    <div className="flex flex-col items-center gap-3 px-4 py-16 text-center">
      <Palette aria-hidden="true" className="size-8 text-muted-foreground" />
      <p className="font-heading text-base font-bold text-foreground">Be the first to enter</p>
      <p className="max-w-sm text-sm text-muted-foreground">
        Share your artwork and turn on “Enter the Apex Gallery”.
      </p>
      <Button nativeButton={false} render={<Link href="/create-post" />}>
        Create a post
      </Button>
    </div>
  );
}

export function ArtGallerySection({
  items,
  spotlight,
  categories,
  category,
  onCategoryChange,
  lane,
  onLaneChange,
  isLoading,
  isLoadingMore,
  hasMore,
  sentinelRef,
  error,
  loadMoreError,
  onRetry,
  categoriesError,
  onRetryCategories,
  onSharded,
}: ArtGallerySectionProps) {
  const isEmpty = !isLoading && !error && items.length === 0 && !hasMore;

  return (
    <div className="flex w-full min-w-0 flex-col gap-5">
      <GalleryFilters
        categories={categories}
        category={category}
        onCategoryChange={onCategoryChange}
        lane={lane}
        onLaneChange={onLaneChange}
      />
      {categoriesError && (
        <RetryMessage message={`Couldn’t load categories. ${categoriesError}`} onRetry={onRetryCategories} />
      )}

      {spotlight && (
        <SpotlightCard
          spotlight={spotlight}
          isSelected={category === spotlight.category.slug}
          onSelect={() => onCategoryChange(spotlight.category.slug)}
        />
      )}

      <p role="status" className="sr-only">
        {isLoading ? "Loading artwork" : ""}
      </p>
      {isLoading && <ApexGallerySkeleton />}
      {error && <RetryMessage message={`Couldn’t load the gallery. ${error}`} onRetry={onRetry} />}
      {isEmpty && <EmptyGallery />}

      {items.length > 0 && (
        <div className={GALLERY_GRID}>
          {items.map((post) => (
            <PinterestArtCard key={post.id} post={post} onSharded={onSharded} />
          ))}
        </div>
      )}

      {isLoadingMore && <ApexGallerySkeleton count={4} />}
      {loadMoreError && <RetryMessage message={loadMoreError} onRetry={onRetry} />}
      {hasMore && <div ref={sentinelRef} className="h-4 w-full" aria-hidden="true" />}
    </div>
  );
}
