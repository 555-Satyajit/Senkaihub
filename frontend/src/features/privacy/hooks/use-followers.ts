"use client";

import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useCurrentUser } from "@/features/auth";
import {
  acceptFollowRequest,
  declineFollowRequest,
  fetchFollowers,
  fetchFollowRequests,
  removeFollower,
  type PersonPage,
} from "../api/followers-api";

/** Everything about who follows the signed-in user. */
export const followersKey = ["privacy", "followers"] as const;

function usePeople(list: string, fetchPage: (cursor: string | null) => Promise<PersonPage>) {
  const { user } = useCurrentUser();
  return useInfiniteQuery({
    queryKey: [...followersKey, list, user?.username ?? ""],
    queryFn: ({ pageParam }) => fetchPage(pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    enabled: user !== null,
  });
}

export const useFollowRequests = () => usePeople("requests", fetchFollowRequests);
export const useFollowers = () => usePeople("followers", fetchFollowers);

function useFollowersChange<Input>(change: (input: Input) => Promise<void>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: change,
    // Also after a failure: the request may have been withdrawn meanwhile.
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: followersKey }),
        queryClient.invalidateQueries({ queryKey: ["profile"] }), // the follower count
      ]),
  });
}

export const useAnswerFollowRequest = () =>
  useFollowersChange(({ username, accept }: { username: string; accept: boolean }) =>
    accept ? acceptFollowRequest(username) : declineFollowRequest(username),
  );
export const useRemoveFollower = () => useFollowersChange(removeFollower);
