from django.contrib.auth import get_user_model, logout as django_logout
from apps.users.models import Follow
from django.core.cache import cache
from django.views.decorators.csrf import ensure_csrf_cookie
from ninja import Router, Status
from ninja.decorators import decorate_view
from ninja.security import django_auth

from apps.users import services
from apps.users.schemas import (
    MeOut,
    OnboardingIn,
    ProfileOut,
    ProfileUpdateIn,
    UsernameAvailabilityOut,
)
from common.errors import ErrorOut

User = get_user_model()
PROFILE_CACHE_TTL = 300  # 5 minutes

router = Router(tags=["users"], auth=django_auth)


@router.get("/csrf", response={204: None}, auth=None)
@decorate_view(ensure_csrf_cookie)
def csrf(request):
    """Sets the csrftoken cookie the frontend echoes back in X-CSRFToken."""
    return Status(204, None)


@router.post("/logout", response={204: None, 401: ErrorOut})
def logout(request):
    django_logout(request)
    return Status(204, None)


@router.get("/me", response={200: MeOut, 401: ErrorOut})
def me(request):
    return request.auth


@router.post("/me/onboarding", response={200: MeOut, 400: ErrorOut, 401: ErrorOut, 409: ErrorOut})
def complete_onboarding(request, payload: OnboardingIn):
    return services.complete_onboarding(
        request.auth,
        username=payload.username.strip(),
        avatar_url=payload.avatar_url,
        accept_terms=payload.accept_terms,
    )


@router.get("/username-availability", response={200: UsernameAvailabilityOut, 401: ErrorOut})
def username_availability(request, username: str):
    reason = services.username_problem(username.strip(), user=request.auth)
    return {"available": reason is None, "reason": reason}


@router.patch("/me/profile", response={200: ProfileOut, 401: ErrorOut})
def update_profile(request, payload: ProfileUpdateIn):
    user = request.auth
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(user, field, value)
    if updates:
        user.save(update_fields=list(updates.keys()))
        cache.delete(f"profile:{user.username.lower()}")
    return user


@router.get("/{username}/profile", response={200: ProfileOut, 403: ErrorOut, 404: ErrorOut}, auth=None)
def get_profile(request, username: str):
    cache_key = f"profile:{username.lower()}"
    profile = cache.get(cache_key)
    if profile is None:
        user = User.objects.filter(username__iexact=username).first()
        if user is None:
            return Status(404, {"code": "not_found", "message": "User not found."})
        profile = {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "bio": user.bio,
            "avatar_url": user.avatar_url,
            "banner_url": user.banner_url,
            "is_private": user.is_private,
            "shards_earned": user.shards_earned,
            "date_joined": user.date_joined,
        }
        cache.set(cache_key, profile, timeout=PROFILE_CACHE_TTL)

    viewer_id = request.user.id if request.user.is_authenticated else None
    if profile["is_private"] and viewer_id != profile["id"]:
        return Status(403, {"code": "private_profile", "message": "This profile is private."})
    followers_count = Follow.objects.filter(following_id=profile["id"]).count()
    following_count = Follow.objects.filter(follower_id=profile["id"]).count()
    is_following = (
        Follow.objects.filter(follower_id=viewer_id, following_id=profile["id"]).exists()
        if viewer_id and viewer_id != profile["id"]
        else False
    )
    return {
        **profile,
        "followers_count": followers_count,
        "following_count": following_count,
        "is_following": is_following,
    }


@router.post("/{username}/follow", response={204: None, 400: ErrorOut, 401: ErrorOut, 404: ErrorOut})
def follow_user(request, username: str):
    target = User.objects.filter(username__iexact=username).first()
    if target is None:
        return Status(404, {"code": "not_found", "message": "User not found."})
    if target.id == request.auth.id:
        return Status(400, {"code": "invalid", "message": "Cannot follow yourself."})
    Follow.objects.get_or_create(follower=request.auth, following=target)
    return Status(204, None)


@router.delete("/{username}/follow", response={204: None, 401: ErrorOut, 404: ErrorOut})
def unfollow_user(request, username: str):
    target = User.objects.filter(username__iexact=username).first()
    if target is None:
        return Status(404, {"code": "not_found", "message": "User not found."})
    Follow.objects.filter(follower=request.auth, following=target).delete()
    return Status(204, None)
