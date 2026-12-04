// Built-in avatars live at /public/avatars/1.svg ... /public/avatars/380.svg.
// Keep in sync with AVATAR_COUNT in backend apps/users/services.py.
export const AVATAR_COUNT = 380;
export const AVATAR_PAGE_SIZE = 16;

export function avatarUrl(index: number): string {
  return `/avatars/${index}.svg`;
}

export const DEFAULT_AVATAR_URL = avatarUrl(1);

/** One page of avatar URLs starting at `offset` (0-based), wrapping past the last avatar. */
export function avatarPage(offset: number, size = AVATAR_PAGE_SIZE): string[] {
  return Array.from({ length: size }, (_, i) => avatarUrl(((offset + i) % AVATAR_COUNT) + 1));
}

export function nextAvatarOffset(offset: number, size = AVATAR_PAGE_SIZE): number {
  return (offset + size) % AVATAR_COUNT;
}

/** Accessible name for an avatar option, e.g. "Avatar 12". */
export function avatarLabel(url: string): string {
  const match = /\/avatars\/(\d+)\.svg$/.exec(url);
  return match ? `Avatar ${match[1]}` : "Avatar";
}
