from .models import Post
from .selectors import _serialize_author


def build_hof_snapshot(post: Post) -> dict:
    """Build the immutable Hall of Fame snapshot dict for a post."""
    author = _serialize_author(post.author)
    category = post.category
    return {
        "post_public_id": str(post.public_id),
        "title": post.title,
        "thumbnail_url": post.thumbnail_url,
        "image_url": post.image_url,
        "blur_data_url": post.blur_data_url,
        "category_slug": category.slug,
        "category_name": category.name,
        "author_username": author["username"],
        "author_display_name": author["display_name"],
        "author_avatar_url": author["avatar_url"],
    }
