from ninja import Router, Schema

from apps.flags.services import get_all_flags

router = Router(tags=["flags"])


class FlagsResponseSchema(Schema):
    """Response schema for all effective feature flags."""

    flags: dict[str, bool]


@router.get("/", response=FlagsResponseSchema, auth=None)
def list_flags(request: object) -> dict[str, dict[str, bool]]:
    """Return all effective feature flags for the frontend."""
    return {"flags": get_all_flags()}
