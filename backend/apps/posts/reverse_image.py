"""One-click reverse-image search links for admins checking where a post's art came from."""

from urllib.parse import quote

# (name, URL template). Pixiv and X art turns up best on SauceNAO and ascii2d.
ENGINES = [
    ("SauceNAO", "https://saucenao.com/search.php?url={q}"),
    ("ascii2d", "https://ascii2d.net/search/url/{q}"),
    ("Google Lens", "https://lens.google.com/uploadbyurl?url={q}"),
    ("Yandex", "https://yandex.com/images/search?rpt=imageview&url={q}"),
    ("TinEye", "https://tineye.com/search?url={q}"),
]


def reverse_image_links(image_url: str) -> list[tuple[str, str]]:
    """(engine name, search URL) pairs for the full-size image; [] when there is no image."""
    if not image_url:
        return []
    q = quote(image_url, safe="")
    return [(name, template.format(q=q)) for name, template in ENGINES]
