import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { currentUserKey } from "@/features/auth";
import { ApiRequestError } from "@/lib/api/errors";
import {
  fetchProfile,
  fetchProfileCard,
  followUser,
  unfollowUser,
  updateMyProfile,
  type ProfileUpdatePayload,
} from "../api/profile-api";

export const profileKeys = {
  all: ["profile"] as const,
  detail: (username: string) => ["profile", username.toLowerCase()] as const,
  card: (username: string) => ["profile", username.toLowerCase(), "card"] as const,
};

// 403 (private) and 404 (missing) will not change on retry.
const retryProfile = (failureCount: number, error: unknown) =>
  !(error instanceof ApiRequestError && error.status < 500) && failureCount < 2;

export function useProfile(username: string | undefined) {
  return useQuery({
    queryKey: profileKeys.detail(username ?? ""),
    queryFn: () => fetchProfile(username!),
    enabled: Boolean(username),
    staleTime: 30_000,
    retry: retryProfile,
  });
}

/** What anybody may see of a private account. */
export function useProfileCard(username: string | undefined, isPrivate: boolean) {
  return useQuery({
    queryKey: profileKeys.card(username ?? ""),
    queryFn: () => fetchProfileCard(username!),
    enabled: Boolean(username) && isPrivate,
    staleTime: 30_000,
    retry: retryProfile,
  });
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ProfileUpdatePayload) => updateMyProfile(payload),
    onSuccess: (updated) => {
      // The response is the full profile, follow counts included.
      queryClient.setQueryData(profileKeys.detail(updated.username), updated);
      queryClient.invalidateQueries({ queryKey: currentUserKey });
    },
  });
}

// A follow changes the target's follower count and the viewer's following count,
// so refresh every cached profile.
export function useFollowUser(username: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => followUser(username),
    onSettled: () => queryClient.invalidateQueries({ queryKey: profileKeys.all }),
  });
}

export function useUnfollowUser(username: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => unfollowUser(username),
    onSettled: () => queryClient.invalidateQueries({ queryKey: profileKeys.all }),
  });
}
