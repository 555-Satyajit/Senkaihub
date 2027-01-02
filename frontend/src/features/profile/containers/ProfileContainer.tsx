"use client";

import { useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useIsHydrated } from "@/hooks/use-is-hydrated";
import { useCurrentUser } from "@/features/auth";
import { useBannerUpload } from "@/features/media";
import { Button } from "@/components/ui/button";
import { runPrivacyAction, useUnblockUser } from "@/features/privacy";
import { ProfileHeaderCard } from "../components/ProfileHeaderCard";
import { ProfileLevelProgress } from "../components/ProfileLevelProgress";
import { ProfileShowcaseTabs } from "../components/ProfileShowcaseTabs";
import { EditProfileDialog } from "../components/EditProfileDialog";
import { ProfilePageSkeleton } from "../components/ProfilePageSkeleton";
import { ProfileStatusMessage } from "../components/ProfileStatusMessage";
import { ArtProfilesContainer } from "./ArtProfilesContainer";
import { ProfileMenuContainer } from "./ProfileMenuContainer";
import {
  useProfile,
  useProfileCard,
  useUpdateProfile,
  useFollowUser,
  useUnfollowUser,
} from "../hooks/use-profile";
import { useUserPosts } from "../hooks/use-user-posts";
import {
  editProfileDefaults,
  toProfileUpdate,
  type EditProfileValues,
} from "../model/edit-profile-schema";
import { isEditLink, withoutEditParam } from "../model/edit-profile-link";
import { profileLoadState, profileSaveError, type ProfileSaveError } from "../model/profile-errors";
import { isOwnProfile, profileTarget, toPrivateView, toProfileView } from "../model/profile-view";

const LOAD_MESSAGES = {
  blocked: "You blocked this account.",
  private: "This account is private. Follow to see their posts.",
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
  const loadState = profileQuery.isError ? profileLoadState(profileQuery.error) : null;
  const cardQuery = useProfileCard(target, loadState === "private");
  const retry = () => void (loadState === "private" ? cardQuery : profileQuery).refetch();
  const updateProfile = useUpdateProfile();
  const followUser = useFollowUser(target ?? "");
  const unfollowUser = useUnfollowUser(target ?? "");
  const unblock = useUnblockUser();
  const [followWarning, setFollowWarning] = useState<string | null>(null);
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(isEditLink(useSearchParams()));
  const bannerUpload = useBannerUpload();
  const userPostsQuery = useUserPosts(target);
  const userPosts = userPostsQuery.data?.items ?? [];

  const handleEditDialogChange = (open: boolean) => {
    // Each edit starts without a leftover upload; an unsaved one is cleaned up server-side.
    if (open) bannerUpload.reset();
    setIsEditDialogOpen(open);
    // Opened from Settings: a reload shouldn't open it again.
    if (!open) window.history.replaceState(null, "", withoutEditParam(window.location.href));
  };

  if (!isHydrated || (!target && isMeLoading)) return <ProfilePageSkeleton />;
  if (!target) {
    return <ProfileStatusMessage message="Sign in to see your profile." signInHref="/login?next=/profile" />;
  }
  const toggleFollow = (isFollowingOrAsked: boolean) => {
    if (!me) {
      setFollowWarning("Please sign in to follow users.");
      return;
    }
    setFollowWarning(null);
    const mutation = isFollowingOrAsked ? unfollowUser : followUser;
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

  if (loadState === "private" && !cardQuery.isError) {
    const card = cardQuery.data;
    if (!card) return <ProfilePageSkeleton />;
    const person = toPrivateView(card);
    return (
      <div className="w-full flex flex-col gap-6 max-w-[1100px] mx-auto pb-10">
        <ProfileHeaderCard
          profile={person}
          isPrivate
          isFollowing={false}
          isRequested={card.is_requested}
          isFollowPending={followUser.isPending || unfollowUser.isPending}
          onToggleFollow={() => toggleFollow(card.is_requested)}
          onMessageClick={handleMessageClick}
          followWarning={followWarning}
          menu={me && <ProfileMenuContainer username={card.username} name={person.name} />}
        />
        <ProfileStatusMessage message={LOAD_MESSAGES.private} />
      </div>
    );
  }
  if (loadState) {
    // A private account whose card didn't load either.
    const state = loadState === "private" ? profileLoadState(cardQuery.error) : loadState;
    return (
      <ProfileStatusMessage
        message={LOAD_MESSAGES[state]}
        onRetry={state === "error" ? retry : undefined}
        action={
          state === "blocked" && (
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={unblock.isPending}
              onClick={() =>
                void runPrivacyAction(
                  () => unblock.mutateAsync(target),
                  `You unblocked @${target}.`,
                )
              }
            >
              Unblock
            </Button>
          )
        }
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

  return (
    <div className="w-full flex flex-col gap-6 max-w-[1100px] mx-auto pb-10">
      <ProfileHeaderCard
        profile={profile}
        isOwnProfile={isOwn}
        onEditProfile={() => handleEditDialogChange(true)}
        isFollowing={apiProfile.is_following}
        isFollowPending={followUser.isPending || unfollowUser.isPending}
        onToggleFollow={() => toggleFollow(apiProfile.is_following)}
        onMessageClick={handleMessageClick}
        followWarning={followWarning}
        menu={
          me && <ProfileMenuContainer username={apiProfile.username} name={profile.name} />
        }
      />

      {/* Levels have no API yet; the bar appears once a profile has one. */}
      {profile.level && (
        <ProfileLevelProgress
          level={profile.level}
          nextLevel={profile.nextLevel}
          progress={profile.levelProgress}
        />
      )}

      {userPostsQuery.isError && (
        <div role="alert" className="flex items-center justify-between gap-3 rounded-lg border border-border bg-card px-4 py-3">
          <p className="text-xs text-muted-foreground">Couldn&apos;t load posts.</p>
          <Button variant="outline" size="sm" onClick={() => void userPostsQuery.refetch()}>
            Try again
          </Button>
        </div>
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
          artProfiles={<ArtProfilesContainer username={apiProfile.username} />}
          bannerUpload={{ state: bannerUpload.state, onUpload: bannerUpload.upload }}
        />
      )}
    </div>
  );
}
