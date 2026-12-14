from urllib.parse import parse_qs, urlsplit

import pytest
from django.contrib.admin.sites import AdminSite
from django.urls import reverse

from apps.posts.admin import PostAdmin
from apps.posts.models import Post, PostCategory
from apps.posts.reverse_image import reverse_image_links

TRICKY_URL = "https://media.test/posts/1/a b.webp?v=2&x=1#frag"


def test_links_cover_every_engine_with_the_url_fully_encoded():
    links = reverse_image_links(TRICKY_URL)
    assert [name for name, _ in links] == ["SauceNAO", "ascii2d", "Google Lens", "Yandex", "TinEye"]
    encoded = "https%3A%2F%2Fmedia.test%2Fposts%2F1%2Fa%20b.webp%3Fv%3D2%26x%3D1%23frag"
    for _, href in links:
        assert encoded in href
        assert "#" not in href  # a raw # would cut the source URL off at the fragment


@pytest.mark.parametrize("index", [0, 2, 3, 4])
def test_query_param_engines_decode_back_to_the_source_url(index):
    _, href = reverse_image_links(TRICKY_URL)[index]
    assert parse_qs(urlsplit(href).query)["url"] == [TRICKY_URL]


def test_ascii2d_puts_the_url_in_the_path():
    _, href = reverse_image_links(TRICKY_URL)[1]
    assert href.startswith("https://ascii2d.net/search/url/https%3A%2F%2F")


def test_no_links_without_an_image():
    assert reverse_image_links("") == []


def _admin_field(post: Post) -> str:
    return str(PostAdmin(Post, AdminSite()).reverse_image_search(post))


def test_admin_field_uses_the_full_image_not_the_thumbnail():
    post = Post(image_url="https://media.test/full.webp", thumbnail_url="https://media.test/t.webp")
    html = _admin_field(post)
    assert html.count('target="_blank" rel="noopener noreferrer"') == 5
    assert "full.webp" in html
    assert "t.webp" not in html
    assert "&amp;url=" in html  # Yandex's & is HTML-escaped in the href


def test_admin_field_is_empty_for_a_post_without_an_image():
    assert _admin_field(Post(image_url="")) == "-"


@pytest.mark.django_db
def test_post_change_page_shows_the_links(admin_client, admin_user):
    category = PostCategory.objects.create(name="Anime", slug="anime")
    post = Post.objects.create(
        author=admin_user, category=category, title="Art", image_url="https://media.test/a.webp"
    )
    res = admin_client.get(reverse("admin:posts_post_change", args=[post.pk]))
    assert res.status_code == 200
    assert "https://saucenao.com/search.php?url=https%3A%2F%2Fmedia.test%2Fa.webp" in res.text
