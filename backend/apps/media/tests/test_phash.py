"""Perceptual hashes and the duplicate check. CI also runs this file on Postgres (raw SQL path)."""

import random
from datetime import timedelta
from io import BytesIO

import pytest
from django.core.management import call_command
from django.db import connection
from django.utils import timezone
from PIL import Image, ImageDraw, ImageOps

from apps.media import images, selectors
from apps.media.duplicates import MAX_MATCHES, check_duplicate_image
from apps.media.models import MediaUpload
from apps.media.scanners import scan_post_upload
from apps.media.scanners.phash import distance, hash_pair, to_signed
from apps.media.tasks import check_duplicate_image_task, check_missed_duplicates_task
from apps.moderation.models import IntegritySignal
from apps.moderation.queue_services import decide_signal
from apps.posts.models import Post, PostCategory
from apps.posts.schemas import PostCreateIn
from apps.posts.services import create_post
from apps.users.tests.factories import UserFactory

MAX_DISTANCE = 8


def art(seed: int, size=(900, 1200)) -> Image.Image:
    """A made-up picture: big soft shapes on a background, like most illustrations."""
    rng = random.Random(seed)  # noqa: S311
    image = Image.new("RGB", size, tuple(rng.randrange(256) for _ in range(3)))
    draw = ImageDraw.Draw(image)
    for _ in range(14):
        x, y = rng.randrange(size[0]), rng.randrange(size[1])
        w, h = rng.randrange(150, 500), rng.randrange(150, 500)
        color = tuple(rng.randrange(256) for _ in range(3))
        draw.ellipse((x - w // 2, y - h // 2, x + w // 2, y + h // 2), fill=color)
    return image


def sketch(seed: int, low=0.36, high=0.64) -> Image.Image:
    """Thin black lines on white paper, by default small and in the middle of the page."""
    rng = random.Random(seed)  # noqa: S311
    image = Image.new("RGB", (1000, 1000), "white")
    draw = ImageDraw.Draw(image)
    for _ in range(rng.randint(5, 12)):
        points = [
            (rng.uniform(low, high) * 1000, rng.uniform(low, high) * 1000)
            for _ in range(rng.randint(2, 5))
        ]
        draw.line(points, fill="black", width=5)
    return image


def saved(image: Image.Image, fmt="JPEG", **kwargs) -> Image.Image:
    out = BytesIO()
    image.save(out, fmt, **kwargs)
    return images.open_image(out.getvalue())


def closest(a: Image.Image, b: Image.Image) -> int:
    normal, mirrored = hash_pair(a)
    other, _ = hash_pair(b)
    return min(distance(other, normal), distance(other, mirrored))


def cropped(image: Image.Image) -> Image.Image:
    """3% off each dimension."""
    x, y = image.width * 3 // 200, image.height * 3 // 200
    return image.crop((x, y, image.width - x, image.height - y))


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize(
    "change",
    [
        lambda image: image.resize((image.width // 2, image.height // 2)),
        lambda image: saved(image, quality=60),
        cropped,
        ImageOps.mirror,
        lambda image: saved(ImageOps.mirror(image).resize((450, 600)), "WEBP", quality=60),
    ],
    ids=["half size", "jpeg q60", "cropped", "mirrored", "mirrored, small, webp"],
)
def test_a_changed_copy_stays_close(seed, change):
    assert closest(art(seed), change(art(seed))) <= MAX_DISTANCE


def test_unrelated_images_are_far_apart():
    pictures = [art(seed) for seed in range(5)]
    for index, one in enumerate(pictures):
        for other in pictures[index + 1 :]:
            assert closest(one, other) > MAX_DISTANCE


@pytest.mark.parametrize("area", [(0.36, 0.64), (0.1, 0.9)], ids=["small", "large"])
def test_unrelated_line_art_on_white_paper_does_not_match(area):
    hashes = [pair for seed in range(60) if (pair := hash_pair(sketch(seed, *area)))]
    assert len(hashes) > 50  # not fixed by leaving line art out
    for index, (normal, mirrored) in enumerate(hashes):
        for other, _ in hashes[index + 1 :]:
            assert min(distance(other, normal), distance(other, mirrored)) > MAX_DISTANCE


@pytest.mark.parametrize("seed", range(5))
def test_a_changed_copy_of_line_art_stays_close(seed):
    original = sketch(seed)
    small = original.resize((500, 500))
    for copy in (saved(small, quality=60), ImageOps.mirror(small), cropped(original)):
        assert closest(original, copy) <= MAX_DISTANCE
    more_paper = Image.new("RGB", (1400, 1200), "white")
    more_paper.paste(original, (300, 50))
    assert closest(original, more_paper) <= MAX_DISTANCE


@pytest.mark.parametrize(
    "image",
    [
        Image.new("RGB", (400, 400), "white"),
        Image.linear_gradient("L").rotate(90),
        Image.new("RGBA", (400, 400), (0, 0, 0, 0)),
    ],
    ids=["blank", "gradient", "transparent"],
)
def test_plain_images_have_no_hash(image):
    assert hash_pair(image) is None


def test_hashes_fit_a_signed_bigint():
    assert to_signed(2**64 - 1) == -1
    assert to_signed(2**63) == -(2**63)
    assert to_signed(2**63 - 1) == 2**63 - 1
    assert distance(-1, 0) == 64


@pytest.fixture
def make_post(db):
    category = PostCategory.objects.create(name="Art", slug="art")

    def make_post(image=None, author=None, **fields):
        author = author or UserFactory()
        upload = MediaUpload.objects.create(
            owner=author,
            kind="post",
            status="ready",
            content_type="image/jpeg",
            result_key="posts/1/a.webp",
        )
        if image is not None:
            scan_post_upload(upload, b"", image)
        return Post.objects.create(
            author=author, category=category, title="Art", image_upload=upload, **fields
        )

    return make_post


def _signals(post):
    return list(IntegritySignal.objects.filter(post=post, kind="duplicate_image"))


@pytest.mark.django_db
def test_a_mirrored_copy_flags_both_posts_once(make_post):
    first = make_post(art(1))
    copy = make_post(ImageOps.mirror(art(1)))
    make_post(art(2))
    assert check_duplicate_image(copy.id) == 1
    check_duplicate_image_task(copy.id)  # delivered twice
    check_duplicate_image_task(first.id)  # and the first post's own check ran late
    (on_copy,), (on_first,) = _signals(copy), _signals(first)
    assert IntegritySignal.objects.count() == 2
    assert (on_copy.severity, on_copy.subject_user) == ("high", copy.author)
    assert on_copy.details["same_image_as"] == str(first.public_id)
    assert (on_copy.details["posted"], on_first.details["posted"]) == ("after it", "before it")
    assert on_first.details["same_image_as"] == str(copy.public_id)
    copy.refresh_from_db()
    assert copy.apex_status == "eligible"  # evidence only


@pytest.mark.django_db
def test_own_reuploads_unhashed_and_unposted_images_do_not_match(make_post):
    first = make_post(art(1))
    again = make_post(art(1), author=first.author)
    assert check_duplicate_image(again.id) == 0
    assert check_duplicate_image(make_post().id) == 0
    make_post(art(3)).delete()  # its upload stays, without a post
    assert check_duplicate_image(make_post(art(3)).id) == 0
    assert check_duplicate_image(0) == 0
    assert not IntegritySignal.objects.exists()


@pytest.mark.django_db
def test_a_dismissed_pair_stays_dismissed_and_a_third_copy_is_new_evidence(make_post):
    first, copy = make_post(art(1)), make_post(art(1))
    check_duplicate_image(copy.id)
    decide_signal(_signals(first)[0], by=UserFactory(), confirmed=False)
    check_duplicate_image(copy.id)
    assert [signal.status for signal in _signals(first)] == ["dismissed"]
    check_duplicate_image(make_post(art(1)).id)
    assert sorted(signal.status for signal in _signals(first)) == ["dismissed", "open"]


@pytest.mark.django_db
def test_only_the_closest_copies_are_recorded(make_post):
    for _ in range(MAX_MATCHES + 2):
        make_post(art(1))
    copy = make_post(art(1))
    assert check_duplicate_image(copy.id) == MAX_MATCHES
    assert len(_signals(copy)) == MAX_MATCHES


@pytest.mark.django_db
def test_similar_posts_come_closest_first_with_signed_hashes(make_post):
    me = UserFactory()
    posts = [make_post() for _ in range(4)]
    for post, phash in zip(posts, (-1, 0b111 ^ -1, 0, 2**63 - 1), strict=True):
        MediaUpload.objects.filter(pk=post.image_upload_id).update(phash=phash)
    found = selectors.find_similar_post_uploads(-1, 5, exclude_owner_id=me.id, max_distance=3)
    assert found == [
        (posts[0].image_upload_id, posts[0].id, 0),
        (posts[3].image_upload_id, posts[3].id, 1),
        (posts[2].image_upload_id, posts[2].id, 2),  # through the mirror hash
        (posts[1].image_upload_id, posts[1].id, 3),
    ]


@pytest.mark.django_db
@pytest.mark.skipif(connection.vendor != "postgresql", reason="needs Postgres' bit_count")
def test_postgres_and_python_agree(make_post, monkeypatch):
    rng = random.Random(7)  # noqa: S311
    base = rng.getrandbits(64)
    for _ in range(40):
        near = base
        for bit in rng.sample(range(64), rng.randrange(14)):
            near ^= 1 << bit
        MediaUpload.objects.filter(pk=make_post().image_upload_id).update(phash=to_signed(near))
    args = (to_signed(base), to_signed(rng.getrandbits(64)), 0, 8)
    in_sql = selectors.find_similar_post_uploads(*args)
    monkeypatch.setattr(connection, "vendor", "sqlite")
    assert in_sql and in_sql == selectors.find_similar_post_uploads(*args)


@pytest.mark.django_db
def test_a_new_post_is_checked_after_it_is_saved(make_post, django_capture_on_commit_callbacks):
    first = make_post(art(1))
    thief = UserFactory()
    upload = MediaUpload.objects.create(
        owner=thief, kind="post", status="ready", content_type="image/jpeg", result_key="posts/2/b"
    )
    scan_post_upload(upload, b"", art(1))
    with django_capture_on_commit_callbacks(execute=True):
        data = PostCreateIn(title="Mine", category_slug="art", image_upload_id=upload.id)
        create_post(thief, data)
        assert not _signals(first)
    assert len(_signals(first)) == 1


@pytest.mark.django_db
def test_backfill_hashes_old_posts_once(make_post, fake_r2):
    out = BytesIO()
    art(1).save(out, "WEBP")
    fake_r2.objects["posts/1/old.webp"] = out.getvalue()
    posted = timezone.now() - timedelta(minutes=5)
    legacy = make_post(image_url="https://media.test/posts/1/old.webp")
    Post.objects.filter(pk=legacy.pk).update(image_upload=None, created_at=posted)
    unhashed = make_post(image_url="https://media.test/posts/1/old.webp")
    gone = make_post(image_url="https://media.test/posts/1/gone.webp")
    foreign = make_post(image_url="https://elsewhere.test/a.webp")
    call_command("backfill_post_phashes", batch_size=1)
    uploads = MediaUpload.objects.count()
    call_command("backfill_post_phashes")

    assert MediaUpload.objects.count() == uploads
    legacy.refresh_from_db()
    upload = legacy.image_upload
    assert (upload.result_key, upload.created_at) == ("posts/1/old.webp", posted)
    assert upload.claimed_at is not None  # or the hourly purge would delete the file
    unhashed.image_upload.refresh_from_db()
    assert upload.phash == unhashed.image_upload.phash is not None
    for post in (gone, foreign):
        post.image_upload.refresh_from_db()
        assert post.image_upload.phash is None
    assert not IntegritySignal.objects.exists()


@pytest.mark.django_db
def test_a_lost_check_is_made_up_for_once(make_post, monkeypatch):
    first, copy = make_post(art(1)), make_post(art(1))
    check_missed_duplicates_task()
    assert not IntegritySignal.objects.exists()  # just posted: their own checks may still run

    Post.objects.update(created_at=timezone.now() - timedelta(hours=1))
    with monkeypatch.context() as broken:
        broken.setattr(selectors, "find_similar_post_uploads", lambda *args, **kwargs: 1 / 0)
        check_missed_duplicates_task()
    assert not MediaUpload.objects.filter(duplicates_checked_at__isnull=False).exists()

    check_missed_duplicates_task()
    assert len(_signals(first)) == len(_signals(copy)) == 1
    assert not MediaUpload.objects.filter(duplicates_checked_at__isnull=True).exists()


@pytest.mark.django_db
def test_backfilled_posts_are_not_checked(make_post, fake_r2):
    out = BytesIO()
    art(1).save(out, "WEBP")
    fake_r2.objects["posts/1/old.webp"] = out.getvalue()
    for _ in range(2):
        make_post(image_url="https://media.test/posts/1/old.webp")
    call_command("backfill_post_phashes")
    Post.objects.update(created_at=timezone.now() - timedelta(hours=1))
    check_missed_duplicates_task()
    assert not IntegritySignal.objects.exists()
