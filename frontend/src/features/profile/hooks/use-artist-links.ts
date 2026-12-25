import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { addArtistLink, deleteArtistLink, fetchMyArtistLinks } from "../api/artist-links-api";
import { profileKeys } from "./use-profile";

// Keyed by user, so signing in as someone else never shows the previous user's codes.
export const artistLinksKey = (username: string) => ["artist-links", username.toLowerCase()] as const;

/** The signed-in user's own links. */
export function useMyArtistLinks(username: string) {
  return useQuery({
    queryKey: artistLinksKey(username),
    queryFn: fetchMyArtistLinks,
    staleTime: 0, // an admin may have decided since the last look
  });
}

export function useAddArtistLink(username: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (profileUrl: string) => addArtistLink(profileUrl),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: artistLinksKey(username) }),
  });
}

/** Removing the last verified link also removes the badge, so the profile is refreshed too. */
export function useDeleteArtistLink(username: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (linkId: number) => deleteArtistLink(linkId),
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: artistLinksKey(username) }),
        queryClient.invalidateQueries({ queryKey: profileKeys.detail(username) }),
      ]),
  });
}
