/** The clan's posts without the pinned ones, which are shown above them. */
export function withoutPinned<Post extends { id: string }>(
  posts: readonly Post[],
  pinned: readonly { id: string }[],
): Post[] {
  const ids = new Set(pinned.map((post) => post.id));
  return posts.filter((post) => !ids.has(post.id));
}

/** What the confirmation says happens to a post that is taken out of the clan. */
export function removalText(post: { isMembersOnly?: boolean; author: { username: string } }): string {
  return post.isMembersOnly
    ? `It isn't deleted, but it was for members only, so only @${post.author.username} will be able to see it.`
    : `It isn't deleted. It stays public as an ordinary post by @${post.author.username}.`;
}
