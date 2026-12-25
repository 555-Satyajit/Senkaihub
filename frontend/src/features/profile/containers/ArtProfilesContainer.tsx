"use client";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ArtProfilesSection } from "../components/ArtProfilesSection";
import { useAddArtistLink, useDeleteArtistLink, useMyArtistLinks } from "../hooks/use-artist-links";
import { artistLinkErrorMessage, toArtistLinkView } from "../model/artist-links";

function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="flex items-center justify-between gap-3 px-6 pt-6 last:pb-6">
      <p className="text-xs text-muted-foreground">{message}</p>
      <Button variant="outline" size="sm" onClick={onRetry}>
        Try again
      </Button>
    </div>
  );
}

/** The signed-in user's "Art profiles" settings. `username` must be their own. */
export function ArtProfilesContainer({ username }: { username: string }) {
  const linksQuery = useMyArtistLinks(username);
  const addLink = useAddArtistLink(username);
  const deleteLink = useDeleteArtistLink(username);
  const retry = () => void linksQuery.refetch();

  if (linksQuery.isPending) {
    return (
      <div role="status" aria-label="Loading art profiles" className="flex flex-col gap-3 p-6">
        <Skeleton className="h-9 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    );
  }
  if (!linksQuery.data) {
    return <LoadError message="We couldn't load your art profiles." onRetry={retry} />;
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
    <>
      {linksQuery.isRefetchError && (
        <LoadError message="We couldn't refresh your art profiles." onRetry={retry} />
      )}
      <ArtProfilesSection
        links={linksQuery.data.map(toArtistLinkView)}
        onAdd={(profileUrl) => attempt(addLink.mutateAsync(profileUrl))}
        onRemove={(linkId) => attempt(deleteLink.mutateAsync(linkId))}
      />
    </>
  );
}
