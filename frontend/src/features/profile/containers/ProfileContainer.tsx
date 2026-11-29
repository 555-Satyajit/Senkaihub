"use client";

import { useState } from "react";
import { ProfileHeaderCard } from "../components/ProfileHeaderCard";
import { ProfileLevelProgress } from "../components/ProfileLevelProgress";
import { ProfileShowcaseTabs } from "../components/ProfileShowcaseTabs";
import { EditProfileDialog } from "../components/EditProfileDialog";
import { UserProfile, sampleUserProfile } from "../model/profile-types";

const LOCAL_PROFILE_STORAGE_KEY = "senkaihub_user_profile";

interface ProfileContainerProps {
  profile?: UserProfile;
  isOwnProfile?: boolean;
}

export function ProfileContainer({ 
  profile: initialProfile = sampleUserProfile, 
  isOwnProfile = true 
}: ProfileContainerProps) {
  const [profileOverride, setProfileOverride] = useState<Partial<UserProfile>>(() => {
    if (!isOwnProfile || typeof window === "undefined") return {};
    try {
      const stored = localStorage.getItem(LOCAL_PROFILE_STORAGE_KEY);
      return stored ? JSON.parse(stored) : {};
    } catch {
      return {};
    }
  });
  const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);

  const currentProfile: UserProfile = {
    ...initialProfile,
    ...profileOverride,
  };

  const handleSaveProfile = (updated: Partial<UserProfile>): boolean => {
    let success = true;
    if (typeof window !== "undefined") {
      try {
        const merged = { ...profileOverride, ...updated };
        localStorage.setItem(LOCAL_PROFILE_STORAGE_KEY, JSON.stringify(merged));
        setProfileOverride(merged);
      } catch (err) {
        console.error("Failed to save profile to storage:", err);
        success = false;
      }
    } else {
      setProfileOverride((prev) => ({ ...prev, ...updated }));
    }
    return success;
  };

  return (
    <div className="w-full flex flex-col gap-6 max-w-[1100px] mx-auto pb-10">
      {/* 1. Profile Top Card (Banner + Stats + Avatar + Bio + Action buttons) */}
      <ProfileHeaderCard 
        profile={currentProfile} 
        isOwnProfile={isOwnProfile}
        onEditProfile={() => setIsEditDialogOpen(true)}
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
