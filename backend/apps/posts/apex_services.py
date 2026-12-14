from .models import Post


def build_hof_snapshot(post: Post) -> dict:
    """Build the immutable Hall of Fame snapshot dict for a post."""
    author = post.author
    category = post.category
    return {
        "post_public_id": str(post.public_id),
        "title": post.title,
        "thumbnail_url": post.thumbnail_url,
        "image_url": post.image_url,
        "blur_data_url": post.blur_data_url,
        "category_slug": category.slug,
        "category_name": category.name,
        "author_username": author.username,
        "author_display_name": getattr(author, "display_name", "") or author.username,
        "author_avatar_url": getattr(author, "avatar_url", "") or "",
    }
