from celery import shared_task

from apps.users import erase_services, services


@shared_task
def recompute_trust_levels_task() -> int:
    """Nightly: refresh every user's trust level. Returns how many changed."""
    return services.recompute_trust_levels()


@shared_task(ignore_result=True)
def erase_deleted_accounts_task() -> int:
    """Daily: erase the accounts deleted more than ACCOUNT_DELETION_DAYS ago."""
    return erase_services.erase_due_accounts()
