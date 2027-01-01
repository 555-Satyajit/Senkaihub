from datetime import date

import pytest

from apps.users import services
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

VALID = {
    "username": "ShadowRonin_42",
    "avatar_url": "/avatars/12.svg",
    "accept_terms": True,
    "date_of_birth": date(2000, 1, 1),
}


@pytest.mark.django_db
def test_complete_onboarding_saves_profile_and_terms():
    user = UserFactory(onboarded_at=None)
    services.complete_onboarding(user, **VALID)
    user.refresh_from_db()
    assert user.username == "ShadowRonin_42"
    assert user.avatar_url == "/avatars/12.svg"
    assert user.terms_version == services.TERMS_VERSION
    assert user.terms_accepted_at is not None
    assert not user.needs_onboarding


@pytest.mark.django_db
def test_complete_onboarding_runs_once():
    user = UserFactory(onboarded_at=None)
    services.complete_onboarding(user, **VALID)
    with pytest.raises(RuleViolation) as exc:
        services.complete_onboarding(user, **{**VALID, "username": "OtherName"})
    assert exc.value.code == "already_onboarded"


@pytest.mark.django_db
def test_complete_onboarding_requires_terms():
    user = UserFactory(onboarded_at=None)
    with pytest.raises(RuleViolation) as exc:
        services.complete_onboarding(user, **{**VALID, "accept_terms": False})
    assert exc.value.code == "terms_not_accepted"


@pytest.mark.django_db
@pytest.mark.parametrize("avatar", ["/avatars/0.svg", "/avatars/381.svg", "https://x.test/a.png"])
def test_complete_onboarding_rejects_unknown_avatars(avatar):
    user = UserFactory(onboarded_at=None)
    with pytest.raises(RuleViolation) as exc:
        services.complete_onboarding(user, **{**VALID, "avatar_url": avatar})
    assert exc.value.code == "invalid_avatar"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("username", "reason"),
    [
        ("ab", "invalid"),
        ("has space", "invalid"),
        ("x" * 25, "invalid"),
        ("Admin", "not_allowed"),
        ("f_u_c_k_er", "not_allowed"),
        ("sh1tlord", "not_allowed"),
        ("KuroSage_7", None),
    ],
)
def test_username_problem(username, reason):
    assert services.username_problem(username) == reason


@pytest.mark.django_db
def test_username_taken_ignores_case_but_not_own_name():
    owner = UserFactory(username="KuroSage")
    assert services.username_problem("kurosage") == "taken"
    assert services.username_problem("kurosage", user=owner) is None


@pytest.mark.django_db
def test_update_profile_strips_text_and_accepts_presets():
    user = UserFactory()
    services.update_profile(
        user,
        display_name="  Kuro  ",
        bio=" Hi ",
        avatar_url="/avatars/7.svg",
        banner_url=f"/banners/{services.BANNER_COUNT}.svg",
    )
    user.refresh_from_db()
    assert user.display_name == "Kuro"
    assert user.bio == "Hi"
    assert user.avatar_url == "/avatars/7.svg"
    assert user.banner_url == f"/banners/{services.BANNER_COUNT}.svg"


@pytest.mark.django_db
def test_update_profile_allows_resetting_banner_to_default():
    user = UserFactory(banner_url="/banners/2.svg")
    services.update_profile(user, banner_url="")
    user.refresh_from_db()
    assert user.banner_url == ""


@pytest.mark.django_db
def test_update_profile_rejects_blocked_display_name():
    with pytest.raises(RuleViolation) as exc:
        services.update_profile(UserFactory(), display_name="sh1t lord")
    assert exc.value.code == "display_name_not_allowed"


@pytest.mark.django_db
@pytest.mark.parametrize("banner", ["/banners/0.svg", "/banners/9.svg", "/avatars/1.svg", "x"])
def test_update_profile_rejects_unknown_banners(banner):
    with pytest.raises(RuleViolation) as exc:
        services.update_profile(UserFactory(), banner_url=banner)
    assert exc.value.code == "invalid_banner"


@pytest.mark.django_db
def test_view_profile_hides_private_profiles_from_others():
    owner = UserFactory(is_private=True)
    with pytest.raises(RuleViolation) as exc:
        services.view_profile(owner.username, UserFactory())
    assert exc.value.status == 403
    assert services.view_profile(owner.username, owner)["username"] == owner.username
