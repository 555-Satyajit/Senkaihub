"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useIsHydrated } from "@/hooks/use-is-hydrated";
import { useCurrentUser } from "@/features/auth";
import { useBannerUpload } from "@/features/media";
import { PostItem } from "@/features/feed/model/feed-types";
import { fetchFeedPosts } from "@/features/feed/api/feed-api";
import { ProfileHeaderCard } from "../components/ProfileHeaderCard";
import { ProfileLevelProgress } from "../components/ProfileLevelProgress";
import { ProfileShowcaseTabs } from "../components/ProfileShowcaseTabs";
import { EditProfileDialog } from "../components/EditProfileDialog";
import { ProfilePageSkeleton } from "../components/ProfilePageSkeleton";
import { ProfileStatusMessage } from "../components/ProfileStatusMessage";
import { useProfile, useUpdateProfile, useFollowUser, useUnfollowUser } from "../hooks/use-profile";
import {
  editProfileDefaults,
  toProfileUpdate,
  type EditProfileValues,
} from "../model/edit-profile-schema";
import { profileLoadState, profileSaveError, type ProfileSaveError } from "../model/profile-errors";
import { isOwnProfile, profileTarget, toProfileView } from "../model/profile-view";

const LOAD_MESSAGES = {
  private: "This profile is private.",
  not_found: "User not found.",
  error: "We couldn't load this profile.",
} as const;

interface ProfileContainerProps {
  /** The route's username. Omitted on `/profile`, which shows the signed-in user. */
  username?: string;
}

export function ProfileContainer({ username }: ProfileContainerProps) {
  const router = useRouter();
  const isHydrated = useIsHydrated();
  const { user: me, isLoading: isMeLoading } = useCurrentUser();
  const isOwn = isOwnProfile(me?.username, username);
  const target = profileTarget(me?.username, username);

  const profileQuery = useProfile(target);
  const updateProfile = useUpdateProfile();
  const followUser = useFollowUser(target ?? "");
  const unfollowUser = useUnfollowUser(target ?? "");
  const [followWarning, setFollowWarning] = useState<string | null>(null);
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);
  const bannerUpload = useBannerUpload();
  const [userPosts, setUserPosts] = useState<PostItem[]>([]);

  useEffect(() => {
    if (!target) return;
    let active = true;
    fetchFeedPosts(null, target)
      .then((res) => {
        if (active) setUserPosts(res.items);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [target]);

  const handleEditDialogChange = (open: boolean) => {
    // Each edit starts without a leftover upload; an unsaved one is cleaned up server-side.
    if (open) bannerUpload.reset();
    setIsEditDialogOpen(open);
  };

  if (!isHydrated || (!target && isMeLoading)) return <ProfilePageSkeleton />;
  if (!target) {
    return <ProfileStatusMessage message="Sign in to see your profile." signInHref="/login?next=/profile" />;
  }
  if (profileQuery.isError) {
    const state = profileLoadState(profileQuery.error);
    return (
      <ProfileStatusMessage
        message={LOAD_MESSAGES[state]}
        onRetry={state === "error" ? () => profileQuery.refetch() : undefined}
      />
    );
  }
  if (!profileQuery.data) return <ProfilePageSkeleton />;

  const apiProfile = profileQuery.data;
  const profile = toProfileView(apiProfile);
  const editDefaults = editProfileDefaults(apiProfile);

  const handleSaveProfile = async (values: EditProfileValues): Promise<ProfileSaveError | null> => {
    const payload = toProfileUpdate(editDefaults, values);
    if (Object.keys(payload).length === 0) return null;
    try {
      await updateProfile.mutateAsync(payload);
      return null;
    } catch (error) {
      return profileSaveError(error);
    }
  };

  const handleToggleFollow = () => {
    if (!me) {
      setFollowWarning("Please sign in to follow users.");
      return;
    }
    setFollowWarning(null);
    const mutation = apiProfile.is_following ? unfollowUser : followUser;
    mutation.mutate(undefined, {
      onError: () => setFollowWarning("We couldn't update this follow. Try again."),
    });
  };

  const handleMessageClick = () => {
    if (!me) {
      setFollowWarning("Please sign in to message users.");
      return;
    }
    router.push("/chat");
  };

  return (
    <div className="w-full flex flex-col gap-6 max-w-[1100px] mx-auto pb-10">
      <ProfileHeaderCard
        profile={{
          ...profile,
          stats: {
            ...profile.stats,
            soulShards: userPosts.reduce((sum, p) => sum + p.likesCount, 0),
          },
        }}
        isOwnProfile={isOwn}
        onEditProfile={() => handleEditDialogChange(true)}
        isFollowing={apiProfile.is_following}
        isFollowPending={followUser.isPending || unfollowUser.isPending}
        onToggleFollow={handleToggleFollow}
        onMessageClick={handleMessageClick}
        followWarning={followWarning}
      />

      {/* Levels have no API yet; the bar appears once a profile has one. */}
      {profile.level && (
        <ProfileLevelProgress
          level={profile.level}
          nextLevel={profile.nextLevel}
          progress={profile.levelProgress}
        />
      )}

      <ProfileShowcaseTabs
        posts={userPosts.length > 0 ? userPosts : profile.posts}
        achievements={profile.achievements}
        username={apiProfile.username}
      />

      {isOwn && (
        <EditProfileDialog
          open={isEditDialogOpen}
          onOpenChange={handleEditDialogChange}
          defaults={editDefaults}
          username={apiProfile.username}
          onSave={handleSaveProfile}
          bannerUpload={{ state: bannerUpload.state, onUpload: bannerUpload.upload }}
        />
      )}
    </div>
  );
}
