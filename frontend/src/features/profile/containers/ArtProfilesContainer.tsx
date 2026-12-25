"use client";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ArtProfilesSection } from "../components/ArtProfilesSection";
import { useAddArtistLink, useDeleteArtistLink, useMyArtistLinks } from "../hooks/use-artist-links";
import { artistLinkErrorMessage, toArtistLinkView } from "../model/artist-links";

/** The signed-in user's "Art profiles" settings. `username` must be their own. */
export function ArtProfilesContainer({ username }: { username: string }) {
  const linksQuery = useMyArtistLinks(username);
  const addLink = useAddArtistLink(username);
  const deleteLink = useDeleteArtistLink(username);

  if (linksQuery.isPending) {
    return (
      <div role="status" aria-label="Loading art profiles" className="flex flex-col gap-3 p-6">
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (!linksQuery.data) {
    return (
      <div role="alert" className="flex items-center justify-between gap-3 p-6">
        <p className="text-xs text-muted-foreground">We couldn&apos;t load your art profiles.</p>
        <Button variant="outline" size="sm" onClick={() => void linksQuery.refetch()}>
          Try again
        </Button>
      </div>
    );
  }

  /** Runs a change and returns the error text to show, or null. */
  const attempt = async (change: Promise<unknown>): Promise<string | null> => {
    try {
      await change;
      return null;
    } catch (error) {
      return artistLinkErrorMessage(error);
    }
  };

  return (
    <ArtProfilesSection
      links={linksQuery.data.map(toArtistLinkView)}
      onAdd={(profileUrl) => attempt(addLink.mutateAsync(profileUrl))}
      onRemove={(linkId) => attempt(deleteLink.mutateAsync(linkId))}
    />
  );
}
