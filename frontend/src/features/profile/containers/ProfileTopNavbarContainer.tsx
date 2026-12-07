"use client";

import { useCurrentUser } from "@/features/auth";
import { ProfileTopNavbar } from "../components/ProfileTopNavbar";
import { useProfile } from "../hooks/use-profile";
import { profileDisplayName, profileTarget } from "../model/profile-view";

interface ProfileTopNavbarContainerProps {
  /** The route's username. Omitted on `/profile`, which shows the signed-in user. */
  username?: string;
}

export function ProfileTopNavbarContainer({ username }: ProfileTopNavbarContainerProps) {
  const { user: me } = useCurrentUser();
  const target = profileTarget(me?.username, username);
  // Shares the profile query with ProfileContainer, so this adds no request.
  const { data: profile } = useProfile(target);

  return (
    <ProfileTopNavbar
      name={profile ? profileDisplayName(profile) : ""}
      handle={target ? `@${profile?.username ?? target}` : ""}
    />
  );
}
