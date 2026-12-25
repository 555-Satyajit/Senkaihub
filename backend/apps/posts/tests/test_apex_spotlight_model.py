import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import Client

from apps.posts.admin import ApexSpotlightAdmin
from apps.posts.apex_keys import APEX_GALLERY_CACHE_VER_KEY
from apps.posts.models import ApexSpotlight, PostCategory

User = get_user_model()


@pytest.fixture
def eligible_cat(db):
    return PostCategory.objects.create(
        name="Fan Art", slug="fan-art", is_active=True, is_gallery_eligible=True
    )


@pytest.fixture
def ineligible_cat(db):
    return PostCategory.objects.create(
        name="Discussion", slug="discussion", is_active=True, is_gallery_eligible=False
    )


@pytest.mark.django_db
def test_spotlight_full_clean_accepts_valid_entry(eligible_cat):
    spotlight = ApexSpotlight(
        week_key="2026-W50",
        category=eligible_cat,
        headline="Winter Fan Art Showcase",
    )
    spotlight.full_clean()
    spotlight.save()
    assert str(spotlight) == f"2026-W50: {eligible_cat}"


@pytest.mark.django_db
def test_spotlight_rejects_ineligible_category(ineligible_cat):
    spotlight = ApexSpotlight(week_key="2026-W50", category=ineligible_cat)
    with pytest.raises(ValidationError) as exc:
        spotlight.full_clean()
    assert "category" in exc.value.message_dict


@pytest.mark.django_db
@pytest.mark.parametrize(
    "bad_week",
    ["2026-50", "2026-W5", "26-W50", "2026-W00", "2026-W54", "2026-W99", "invalid", ""],
)
def test_spotlight_rejects_bad_week_key(eligible_cat, bad_week):
    spotlight = ApexSpotlight(week_key=bad_week, category=eligible_cat)
    with pytest.raises(ValidationError) as exc:
        spotlight.full_clean()
    assert "week_key" in exc.value.message_dict


@pytest.mark.django_db
def test_spotlight_unique_week_key(eligible_cat):
    ApexSpotlight.objects.create(week_key="2026-W50", category=eligible_cat)
    with pytest.raises(IntegrityError), transaction.atomic():
        ApexSpotlight.objects.create(week_key="2026-W50", category=eligible_cat)


@pytest.mark.django_db
def test_spotlight_protects_category_from_deletion(eligible_cat):
    ApexSpotlight.objects.create(week_key="2026-W50", category=eligible_cat)
    with pytest.raises(ProtectedError):
        eligible_cat.delete()


@pytest.mark.django_db(transaction=True)
def test_spotlight_admin_create_sets_is_auto_false_and_bumps_cache(eligible_cat, ineligible_cat):
    assert "is_auto" in ApexSpotlightAdmin.readonly_fields
    cache.clear()
    superuser = User.objects.create_superuser(
        username="spot_admin", email="spot_admin@example.com", password="pw"
    )
    client = Client()
    client.force_login(superuser)

    # Non-eligible category is rejected by the admin form
    bad_res = client.post(
        "/admin/posts/apexspotlight/add/",
        data={
            "week_key": "2026-W50",
            "category": str(ineligible_cat.pk),
            "headline": "Nope",
        },
    )
    assert bad_res.status_code == 200
    assert not ApexSpotlight.objects.exists()

    # Valid admin creation succeeds, forces is_auto=False, and bumps cache version
    ok_res = client.post(
        "/admin/posts/apexspotlight/add/",
        data={
            "week_key": "2026-W50",
            "category": str(eligible_cat.pk),
            "headline": "Showcase",
        },
    )
    assert ok_res.status_code == 302
    spotlight = ApexSpotlight.objects.get(week_key="2026-W50")
    assert spotlight.is_auto is False
    ver_after_save = cache.get(APEX_GALLERY_CACHE_VER_KEY)
    assert ver_after_save is not None

    # Deleting via admin also bumps cache version to a fresh value
    del_res = client.post(
        f"/admin/posts/apexspotlight/{spotlight.pk}/delete/",
        data={"post": "yes"},
    )
    assert del_res.status_code == 302
    ver_after_delete = cache.get(APEX_GALLERY_CACHE_VER_KEY)
    assert ver_after_delete is not None
    assert ver_after_delete != ver_after_save
