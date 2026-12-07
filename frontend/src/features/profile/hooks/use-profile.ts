import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchProfile, followUser, unfollowUser, updateMyProfile, type ProfileUpdatePayload } from "../api/profile-api";

export function useProfile(username: string | undefined) {
  return useQuery({
    queryKey: ["profile", username?.toLowerCase()],
    queryFn: () => fetchProfile(username!),
    enabled: Boolean(username),
  });
}

export function useUpdateProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: ProfileUpdatePayload) => updateMyProfile(payload),
    onSuccess: (updated) => {
      queryClient.setQueryData(["profile", updated.username.toLowerCase()], updated);
      queryClient.invalidateQueries({ queryKey: ["auth", "me"] });
    },
  });
}

export function useFollowUser(username: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => followUser(username),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["profile", username.toLowerCase()] });
    },
  });
}

export function useUnfollowUser(username: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => unfollowUser(username),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["profile", username.toLowerCase()] });
    },
  });
}
