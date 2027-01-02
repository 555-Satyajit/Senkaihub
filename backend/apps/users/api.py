from collections.abc import Callable

from django.contrib.auth import logout as django_logout
from django.db import transaction
from django.views.decorators.csrf import ensure_csrf_cookie
from ninja import Router, Status
from ninja.decorators import decorate_view
from ninja.security import django_auth

from apps.flags.decorators import require_feature
from apps.users import (
    artist_link_services,
    block_services,
    deletion_services,
    follow_services,
    selectors,
    services,
)
from apps.users.activity import touch_last_active
from apps.users.models import User
from apps.users.schemas import (
    ArtistLinkIn,
    ArtistLinkOut,
    DateOfBirthIn,
    DeletionIn,
    MeOut,
    OnboardingIn,
    PersonOut,
    PersonPageOut,
    ProfileCardOut,
    ProfileOut,
    ProfileUpdateIn,
    UsernameAvailabilityOut,
)
from common.auth import onboarded_auth, viewer_of
from common.errors import ErrorOut

router = Router(tags=["users"], auth=django_auth)


@router.get("/csrf", response={204: None}, auth=None)
@decorate_view(ensure_csrf_cookie)
def csrf(request):
    """Sets the csrftoken cookie the frontend echoes back in X-CSRFToken."""
    return Status(204, None)


@router.post("/logout", response={204: None, 401: ErrorOut})
def logout(request):
    # Together, so that open event streams are told after the session is gone, not before.
    with transaction.atomic():
        django_logout(request)
    return Status(204, None)


@router.get("/me", response={200: MeOut, 401: ErrorOut})
def me(request):
    touch_last_active(request.auth)
    return request.auth


def _or_sign_out(request, answer: Callable[[], User]) -> User:
    """Run `answer`, and end the session if it refuses the account."""
    with transaction.atomic():  # together, as in logout
        try:
            return answer()
        except services.AccountRefused as error:
            refusal = error
            django_logout(request)
    raise refusal


@router.post(
    "/me/onboarding",
    response={
        200: MeOut,
        400: ErrorOut,
        401: ErrorOut,
        403: ErrorOut,
        409: ErrorOut,
        422: ErrorOut,
    },
)
def complete_onboarding(request, payload: OnboardingIn):
    """Somebody too young gets a 403, and the account is erased."""
    return _or_sign_out(
        request,
        lambda: services.complete_onboarding(
            request.auth,
            username=payload.username.strip(),
            avatar_url=payload.avatar_url,
            accept_terms=payload.accept_terms,
            date_of_birth=payload.date_of_birth,
        ),
    )


@router.post(
    "/me/date-of-birth",
    response={
        200: MeOut,
        400: ErrorOut,
        401: ErrorOut,
        403: ErrorOut,
        409: ErrorOut,
        422: ErrorOut,
    },
)
def add_date_of_birth(request, payload: DateOfBirthIn):
    """For older accounts, once. Somebody too young gets a 403, and the account is locked."""
    return _or_sign_out(
        request, lambda: services.add_date_of_birth(request.auth, payload.date_of_birth)
    )


@router.get("/username-availability", response={200: UsernameAvailabilityOut, 401: ErrorOut})
def username_availability(request, username: str):
    reason = services.username_problem(username.strip(), user=request.auth)
    return {"available": reason is None, "reason": reason}


@router.patch(
    "/me/profile",
    response={200: ProfileOut, 400: ErrorOut, 401: ErrorOut, 403: ErrorOut},
    auth=onboarded_auth,
)
def update_profile(request, payload: ProfileUpdateIn):
    user = services.update_profile(request.auth, **payload.model_dump(exclude_unset=True))
    return services.view_profile(user.username, user)


@router.get(
    "/me/artist-links",
    response={200: list[ArtistLinkOut], 401: ErrorOut, 403: ErrorOut},
    auth=onboarded_auth,
)
def list_artist_links(request):
    return selectors.artist_links_for_owner(request.auth)


@router.post(
    "/me/artist-links",
    response={201: ArtistLinkOut, 400: ErrorOut, 401: ErrorOut, 403: ErrorOut, 409: ErrorOut},
    auth=onboarded_auth,
)
def add_artist_link(request, payload: ArtistLinkIn):
    return Status(201, artist_link_services.add_artist_link(request.auth, payload.profile_url))


@router.delete(
    "/me/artist-links/{link_id}",
    response={204: None, 401: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def delete_artist_link(request, link_id: int):
    artist_link_services.delete_own_link(request.auth, link_id)
    return Status(204, None)


@router.post(
    "/me/deletion",
    response={204: None, 400: ErrorOut, 401: ErrorOut, 403: ErrorOut, 409: ErrorOut, 422: ErrorOut},
    auth=onboarded_auth,
)
@require_feature("account.deletion")
def delete_account(request, payload: DeletionIn):
    """Hide the caller's account now and erase it in 30 days. Signs them out everywhere."""
    with transaction.atomic():  # together, as in logout
        deletion_services.request_deletion(request.auth, confirm_username=payload.confirm_username)
        django_logout(request)
    return Status(204, None)


@router.delete("/me/deletion", response={200: MeOut, 401: ErrorOut, 403: ErrorOut, 409: ErrorOut})
def keep_account(request):
    """Keep an account that waits to be erased, with everything in it. Also while the flag for
    deleting is off: nobody may be stuck half deleted."""
    return deletion_services.keep_account(request.auth)


@router.get(
    "/me/follow-requests",
    response={200: PersonPageOut, 400: ErrorOut, 401: ErrorOut, 403: ErrorOut},
    auth=onboarded_auth,
)
def list_follow_requests(request, cursor: str | None = None):
    """The people who wait for the caller to accept them, latest first."""
    return selectors.follow_requests(request.auth, cursor)


@router.post(
    "/me/follow-requests/{username}/accept",
    response={204: None, 401: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def accept_follow_request(request, username: str):
    follow_services.answer_follow_request(request.auth, username, accept=True)
    return Status(204, None)


@router.delete(
    "/me/follow-requests/{username}",
    response={204: None, 401: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def decline_follow_request(request, username: str):
    """The sender isn't told."""
    follow_services.answer_follow_request(request.auth, username, accept=False)
    return Status(204, None)


@router.get(
    "/me/followers",
    response={200: PersonPageOut, 400: ErrorOut, 401: ErrorOut, 403: ErrorOut},
    auth=onboarded_auth,
)
def list_followers(request, cursor: str | None = None):
    """The caller's own followers, latest first."""
    return selectors.followers(request.auth, cursor)


@router.delete(
    "/me/followers/{username}",
    response={204: None, 401: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def remove_follower(request, username: str):
    """They aren't told."""
    follow_services.remove_follower(request.auth, username)
    return Status(204, None)


@router.get(
    "/me/blocks",
    response={200: list[PersonOut], 401: ErrorOut, 403: ErrorOut},
    auth=onboarded_auth,
)
def list_blocked_accounts(request):
    """The people the caller blocked, latest first."""
    return selectors.blocked_accounts(request.auth)


@router.get(
    "/{username}/profile", response={200: ProfileOut, 403: ErrorOut, 404: ErrorOut}, auth=None
)
def get_profile(request, username: str):
    return services.view_profile(username, viewer_of(request))


@router.get("/{username}/card", response={200: ProfileCardOut, 404: ErrorOut}, auth=None)
def get_profile_card(request, username: str):
    """What everybody may see of somebody, for a private account's page."""
    return services.view_card(username, viewer_of(request))


@router.post(
    "/{username}/follow",
    response={204: None, 400: ErrorOut, 401: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def follow_user(request, username: str):
    """Follow somebody. With a private account this asks them, which the card then shows."""
    follow_services.follow(request.auth, username)
    return Status(204, None)


@router.delete(
    "/{username}/follow",
    response={204: None, 401: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def unfollow_user(request, username: str):
    """Stop following somebody, or withdraw the request to."""
    follow_services.unfollow(request.auth, username)
    return Status(204, None)


@router.post(
    "/{username}/block",
    response={204: None, 400: ErrorOut, 401: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def block_user(request, username: str):
    """Hide the two from each other and end their follows. The other person isn't told."""
    block_services.block_user(request.auth, username)
    return Status(204, None)


@router.delete(
    "/{username}/block",
    response={204: None, 401: ErrorOut, 403: ErrorOut, 404: ErrorOut},
    auth=onboarded_auth,
)
def unblock_user(request, username: str):
    block_services.unblock_user(request.auth, username)
    return Status(204, None)
