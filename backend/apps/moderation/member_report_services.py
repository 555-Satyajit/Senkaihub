"""Reports about people and comments. They stay out of the integrity queue, which is about posts."""

from django.db import transaction
from django.utils import timezone

from apps.clans.access import lock_user
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.posts.models import Post, PostComment
from apps.posts.selectors import _visibility_q
from apps.posts.services import moderator_soft_delete_comments
from apps.users.block_services import user_not_found
from apps.users.selectors import user_by_username
from apps.users.visibility import blocked_by, is_hidden, not_hidden_q
from common.errors import RuleViolation

from .models import MemberReport
from .report_services import MAX_REPORT_NOTE, check_quota

About = MemberReport.About
Status = MemberReport.Status


def report_person(reporter, username: str, *, reason: str, note: str = "") -> MemberReport:
    """Whoever blocked somebody can still report them."""
    person = user_by_username(username)
    if person is None or (
        is_hidden(reporter, person.pk) and not blocked_by(reporter).filter(pk=person.pk).exists()
    ):
        raise user_not_found()
    return _report(reporter, {"about": About.PERSON, "person": person}, reason, note)


def report_comment(reporter, comment_id: int, *, reason: str, note: str = "") -> MemberReport:
    comment = (
        PostComment.objects.filter(not_hidden_q(reporter, "author"), pk=comment_id)
        .filter(is_deleted=False, post__in=Post.objects.filter(_visibility_q(reporter)))
        .select_related("author")
        .first()
    )
    if comment is None:
        raise RuleViolation("comment_not_found", "Comment not found.", status=404)
    return _report(
        reporter,
        {"about": About.COMMENT, "person": comment.author, "comment": comment},
        reason,
        note,
        comment_snapshot=comment.content,
    )


def _report(reporter, subject: dict, reason: str, note: str, **extra) -> MemberReport:
    about = subject["about"]
    if subject["person"].pk == reporter.pk:
        raise RuleViolation("own_report", "You can't report yourself.")
    note = note.strip().replace("\x00", "")
    if len(note) > MAX_REPORT_NOTE:
        raise RuleViolation("note_too_long", f"Notes can be up to {MAX_REPORT_NOTE} characters.")
    with transaction.atomic():
        reporter = lock_user(reporter)  # so two at once can't both pass the next check
        if MemberReport.objects.filter(reporter=reporter, status=Status.OPEN, **subject).exists():
            raise RuleViolation(
                "already_reported",
                f"You already reported this {about}. We're looking at it.",
                status=409,
            )
        check_quota(reporter)
        return MemberReport.objects.create(
            reporter=reporter, reason=reason, note=note, **subject, **extra
        )


def resolve_member_report(report_id: int, *, confirmed: bool, by) -> bool:
    """Confirm or dismiss an open report and tell the reporter. False if someone already did.

    It changes nothing about the person or the comment: that is a decision of its own.
    """
    status = Status.CONFIRMED if confirmed else Status.DISMISSED
    with transaction.atomic():
        resolved = MemberReport.objects.filter(pk=report_id, status=Status.OPEN).update(
            status=status, resolved_by=by, resolved_at=timezone.now()
        )
        if not resolved:
            return False
        reporter_id, about = MemberReport.objects.values_list("reporter", "about").get(pk=report_id)
        notify(
            [] if reporter_id is None else [reporter_id],  # their account was erased
            Notification.Kind.REPORT_DECIDED,
            data={"about": about, "is_upheld": confirmed},
            dedupe_key=f"report:{report_id}",
        )
    return True


def remove_reported_comment(report: MemberReport, *, by) -> bool:
    """Remove the comment, tell its author why, and confirm every open report about it.
    False if it is gone already."""
    if report.comment_id is None:
        return False
    with transaction.atomic():
        if not moderator_soft_delete_comments([report.comment_id], reason=report.reason):
            return False
        same = MemberReport.objects.filter(comment=report.comment_id, status=Status.OPEN)
        for report_id in list(same.values_list("pk", flat=True)):
            resolve_member_report(report_id, confirmed=True, by=by)
    return True
