from celery import shared_task

from apps.users import services


@shared_task
def recompute_trust_levels_task() -> int:
    """Nightly: refresh every user's trust level. Returns how many changed."""
    return services.recompute_trust_levels()
