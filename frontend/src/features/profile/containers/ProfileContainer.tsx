"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useIsHydrated } from "@/hooks/use-is-hydrated";
import { useCurrentUser } from "@/features/auth/hooks/use-current-user";
import { ProfileHeaderCard } from "../components/ProfileHeaderCard";
import { ProfileLevelProgress } from "../components/ProfileLevelProgress";
import { ProfileShowcaseTabs } from "../components/ProfileShowcaseTabs";
import { EditProfileDialog } from "../components/EditProfileDialog";
import { useProfile, useUpdateProfile, useFollowUser, useUnfollowUser } from "../hooks/use-profile";
import { UserProfile, sampleUserProfile } from "../model/profile-types";


interface ProfileContainerProps {
  profile?: UserProfile;
  username?: string;
  isOwnProfile?: boolean;
}

export function ProfileContainer({ 
  profile: initialProfile = sampleUserProfile, 
  username,
  isOwnProfile = true 
}: ProfileContainerProps) {
  const router = useRouter();
  const isHydrated = useIsHydrated();
  const { user: me, isLoading: isMeLoading } = useCurrentUser();
  const effectiveIsOwnProfile =
    username && me?.username
      ? me.username.toLowerCase() === username.toLowerCase()
      : isOwnProfile;
  const targetUsername = username ?? (effectiveIsOwnProfile ? me?.username : initialProfile.handle.replace(/^@/, ""));
  const { data: apiProfile, isLoading: isProfileLoading, error: profileError } = useProfile(targetUsername);
  const updateProfile = useUpdateProfile();
  const followUser = useFollowUser(targetUsername || "");
  const unfollowUser = useUnfollowUser(targetUsername || "");
  const [followWarning, setFollowWarning] = useState<string | null>(null);

  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);

  const isLoading = isOwnProfile && (isMeLoading || isProfileLoading);

  const currentProfile: UserProfile = {
    ...initialProfile,
    ...(isOwnProfile && (!isHydrated || !apiProfile)
      ? {
          name: isHydrated ? me?.username || "" : "",
          handle: isHydrated && me?.username ? `@${me.username}` : "",
          bio: "",
          avatar: isHydrated ? me?.avatar_url || "" : "",
          followers: "0",
          following: "0",
          shardsEarned: "0",
        }
      : {}),
    ...(isHydrated && apiProfile
      ? {
          name: apiProfile.display_name || apiProfile.username,
          handle: `@${apiProfile.username}`,
          bio: apiProfile.bio || "",
          avatar: apiProfile.avatar_url || "",
          followers: apiProfile.followers_count.toLocaleString(),
          following: apiProfile.following_count.toLocaleString(),
          shardsEarned: apiProfile.shards_earned.toLocaleString(),
        }
      : {}),
  };

  const handleSaveProfile = (updated: Partial<UserProfile>): boolean => {
    if (isOwnProfile) {
      updateProfile.mutate({
        ...(updated.name !== undefined ? { display_name: updated.name } : {}),
        ...(updated.bio !== undefined ? { bio: updated.bio } : {}),
        ...(updated.avatar !== undefined ? { avatar_url: updated.avatar } : {}),
      });
    }
    return true;
  };

  const handleToggleFollow = () => {
    if (!me) {
      setFollowWarning("Please sign in to follow users.");
      return;
    }
    setFollowWarning(null);
    if (apiProfile?.is_following) {
      unfollowUser.mutate();
    } else {
      followUser.mutate();
    }
  };

  const handleMessageClick = () => {
    if (!me) {
      setFollowWarning("Please sign in to message users.");
      return;
    }
    router.push("/chat");
  };

  if (isHydrated && profileError) {
    const status = (profileError as { status?: number }).status;
    return (
      <div className="w-full max-w-[1100px] mx-auto py-16 text-center text-muted-foreground">
        {status === 403 ? "This profile is private." : "User not found."}
      </div>
    );
  }

  return (
    <div className="w-full flex flex-col gap-6 max-w-[1100px] mx-auto pb-10">
      {/* 1. Profile Top Card (Banner + Stats + Avatar + Bio + Action buttons) */}
      <ProfileHeaderCard 
        profile={currentProfile} 
        isOwnProfile={effectiveIsOwnProfile}
        onEditProfile={() => setIsEditDialogOpen(true)}
        isFollowing={apiProfile?.is_following}
        onToggleFollow={handleToggleFollow}
        onMessageClick={handleMessageClick}
        followWarning={followWarning}
      />

      {/* 2. XP Level Progress Bar */}
      <ProfileLevelProgress 
        level={currentProfile.level} 
        nextLevel={currentProfile.nextLevel}
        progress={currentProfile.levelProgress} 
      />

      {/* 3. Showcase Tabs (Posts vs Clan War Trophies) */}
      <ProfileShowcaseTabs 
        posts={currentProfile.posts}
        achievements={currentProfile.achievements} 
        username={currentProfile.name}
      />

      {/* 4. Edit Profile Modal Dialog */}
      {isOwnProfile && (
        <EditProfileDialog
          open={isEditDialogOpen}
          onOpenChange={setIsEditDialogOpen}
          profile={currentProfile}
          onSave={handleSaveProfile}
        />
      )}
    </div>
  );
}
