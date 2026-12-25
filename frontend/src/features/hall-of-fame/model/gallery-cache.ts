import type { ApexGalleryPage } from "./apex-types";

/** Gallery pages with one post's shard state replaced. Returns the same object if it isn't there. */
export function withShardResult<T extends { pages: ApexGalleryPage[] }>(
  data: T,
  postId: string,
  shard: { isSharded: boolean; likesCount: number },
): T {
  if (!data.pages.some((page) => page.items.some((post) => post.id === postId))) return data;
  return {
    ...data,
    pages: data.pages.map((page) => ({
      ...page,
      items: page.items.map((post) => (post.id === postId ? { ...post, ...shard } : post)),
    })),
  };
}
