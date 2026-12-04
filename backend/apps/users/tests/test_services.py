import pytest

from apps.users import services
from apps.users.tests.factories import UserFactory
from common.errors import RuleViolation

VALID = {"username": "ShadowRonin_42", "avatar_url": "/avatars/12.svg", "accept_terms": True}


@pytest.mark.django_db
def test_complete_onboarding_saves_profile_and_terms():
    user = UserFactory()
    services.complete_onboarding(user, **VALID)
    user.refresh_from_db()
    assert user.username == "ShadowRonin_42"
    assert user.avatar_url == "/avatars/12.svg"
    assert user.terms_version == services.TERMS_VERSION
    assert user.terms_accepted_at is not None
    assert not user.needs_onboarding


@pytest.mark.django_db
def test_complete_onboarding_runs_once():
    user = UserFactory()
    services.complete_onboarding(user, **VALID)
    with pytest.raises(RuleViolation) as exc:
        services.complete_onboarding(user, **{**VALID, "username": "OtherName"})
    assert exc.value.code == "already_onboarded"


@pytest.mark.django_db
def test_complete_onboarding_requires_terms():
    with pytest.raises(RuleViolation) as exc:
        services.complete_onboarding(UserFactory(), **{**VALID, "accept_terms": False})
    assert exc.value.code == "terms_not_accepted"


@pytest.mark.django_db
@pytest.mark.parametrize("avatar", ["/avatars/0.svg", "/avatars/381.svg", "https://x.test/a.png"])
def test_complete_onboarding_rejects_unknown_avatars(avatar):
    with pytest.raises(RuleViolation) as exc:
        services.complete_onboarding(UserFactory(), **{**VALID, "avatar_url": avatar})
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
