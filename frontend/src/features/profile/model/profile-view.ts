import { mapApiApexChampion } from "@/features/hall-of-fame";
import type { Profile, ProfileCard } from "../api/profile-api";
import type { UserProfile } from "./profile-types";

const countFormat = new Intl.NumberFormat("en-US");

/** The name to show for a profile: the display name, or the username when none is set. */
export function profileDisplayName(profile: Pick<Profile, "display_name" | "username">): string {
  return profile.display_name || profile.username;
}

/**
 * Maps an API profile to the view the profile components render. Posts, achievements, level,
 * and clan have no API yet, so they stay empty and the components show empty states.
 */
export function toProfileView(profile: Profile): UserProfile {
  return {
    name: profileDisplayName(profile),
    handle: `@${profile.username}`,
    avatar: profile.avatar_url,
    bannerImage: profile.banner_url,
    followers: countFormat.format(profile.followers_count),
    following: countFormat.format(profile.following_count),
    shardsEarned: countFormat.format(profile.shards_earned),
    apexChampion: mapApiApexChampion(profile.apex_champion),
    isVerifiedArtist: profile.is_verified_artist,
    bio: profile.bio,
    clanName: "",
    level: "",
    nextLevel: "",
    levelProgress: 0,
    posts: [],
    achievements: [],
  };
}

/** A private account as somebody sees it who isn't accepted: a picture and a name. */
export function toPrivateView(card: ProfileCard): UserProfile {
  return {
    name: profileDisplayName(card),
    handle: `@${card.username}`,
    avatar: card.avatar_url,
    bannerImage: "",
    followers: "",
    following: "",
    shardsEarned: "",
    isVerifiedArtist: false,
    bio: "",
    clanName: "",
    level: "",
    nextLevel: "",
    levelProgress: 0,
    posts: [],
    achievements: [],
  };
}

/** `/profile` (no route username) is always your own; `/profile/<name>` is yours when it matches. */
export function isOwnProfile(meUsername: string | undefined, routeUsername: string | undefined) {
  if (!meUsername) return false;
  return !routeUsername || routeUsername.toLowerCase() === meUsername.toLowerCase();
}

/** Whose profile a route shows: the route's username, or the signed-in user's on `/profile`. */
export function profileTarget(meUsername: string | undefined, routeUsername: string | undefined) {
  return routeUsername ?? meUsername;
}
