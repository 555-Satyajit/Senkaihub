"use client";

import { useRef } from "react";
import { MAX_ARTIST_LINKS, type ArtistLinkView } from "../model/artist-links";
import { AddArtProfileForm } from "./AddArtProfileForm";
import { ArtProfileRow } from "./ArtProfileRow";

export interface ArtProfilesSectionProps {
  links: ArtistLinkView[];
  /** Both resolve to null on success, or to the error text to show. */
  onAdd: (profileUrl: string) => Promise<string | null>;
  onRemove: (linkId: number) => Promise<string | null>;
}

export function ArtProfilesSection({ links, onAdd, onRemove }: ArtProfilesSectionProps) {
  const listRef = useRef<HTMLDivElement>(null);

  const remove = async (linkId: number) => {
    const failure = await onRemove(linkId);
    // The row and its focused button are gone, so keep keyboard users in place.
    if (!failure) listRef.current?.focus();
    return failure;
  };

  return (
    <div className="flex flex-col gap-5 p-6 max-h-[70vh] overflow-y-auto">
      <p className="text-xs leading-relaxed text-muted-foreground">
        Link the profiles where you post your art. Once an admin confirms one is yours, you get a
        Verified Artist badge.
      </p>

      {links.length < MAX_ARTIST_LINKS ? (
        <AddArtProfileForm onAdd={onAdd} />
      ) : (
        <p className="text-xs text-muted-foreground">
          You&apos;ve added the maximum of {MAX_ARTIST_LINKS} profiles. Remove one to add another.
        </p>
      )}

      <div ref={listRef} tabIndex={-1} role="group" aria-label="Your art profiles" className="outline-none">
        {links.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border p-4 text-center text-xs text-muted-foreground">
            No art profiles yet.
          </p>
        ) : (
          <ul className="flex flex-col gap-3">
            {links.map((link) => (
              <ArtProfileRow key={link.id} link={link} onRemove={() => remove(link.id)} />
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
