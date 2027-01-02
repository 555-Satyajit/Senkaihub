"""Reports about people and comments: the evidence, the decision, and who is told what."""

import pytest
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse

from apps.moderation.models import MemberReport
from apps.notifications.models import Notification
from apps.posts.models import PostComment
from apps.posts.tests.factories import PostFactory
from apps.users.models import Block
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def reporter():
    return UserFactory(username="the_reporter")


@pytest.fixture
def author():
    return UserFactory(username="the_author")


@pytest.fixture
def comment(author):
    return PostComment.objects.create(post=PostFactory(), author=author, content="first words")


def _report(reporter, subject, **data):
    client = Client()
    client.force_login(reporter)
    is_comment = isinstance(subject, PostComment)
    response = client.post(
        f"/api/moderation/{'comment' if is_comment else 'person'}-reports",
        {
            **({"comment_id": subject.pk} if is_comment else {"username": subject.username}),
            "reason": "harassment",
            **data,
        },
        content_type="application/json",
    )
    return response.status_code, response.json().get("code")


@pytest.fixture
def act(django_capture_on_commit_callbacks):
    """Runs an action of the admin list on these reports."""
    staff = UserFactory(is_staff=True)
    permissions = Permission.objects.filter(
        content_type__app_label="moderation",
        codename__in=["view_memberreport", "change_memberreport"],
    )
    staff.user_permissions.set(permissions)
    client = Client()
    client.force_login(staff)

    def run(action, *reports):
        with django_capture_on_commit_callbacks(execute=True):
            return client.post(
                reverse("admin:moderation_memberreport_changelist"),
                {"action": action, "_selected_action": [report.pk for report in reports]},
                follow=True,
            )

    return run


def test_reporting_twice_keeps_one_open_report(reporter, author, comment):
    for subject in (author, comment):
        assert _report(reporter, subject) == (201, None)
        assert _report(reporter, subject, reason="spam") == (409, "already_reported")
    assert MemberReport.objects.count() == 2
    # Once it is decided, the same can be reported again.
    MemberReport.objects.update(status="dismissed")
    assert _report(reporter, author) == (201, None)


def test_nobody_reports_themselves(author, comment):
    assert _report(author, author) == (400, "own_report")
    assert _report(author, comment) == (400, "own_report")


def test_only_what_the_reporter_can_see(reporter, author, comment):
    assert _report(reporter, UserFactory.build(username="nobody_here")) == (404, "not_found")
    Block.objects.create(blocker=author, blocked=reporter)
    assert _report(reporter, author) == (404, "not_found")
    assert _report(reporter, comment) == (404, "comment_not_found")
    Block.objects.all().delete()
    # Whoever blocked them still can, from before the block.
    Block.objects.create(blocker=reporter, blocked=author)
    assert _report(reporter, author) == (201, None)
    Block.objects.all().delete()
    PostComment.objects.update(is_deleted=True)
    assert _report(reporter, comment) == (404, "comment_not_found")


def test_the_limit_counts_every_kind_of_report(reporter, author, comment, settings):
    settings.REPORTS_PER_DAY = 2
    assert _report(reporter, author)[0] == _report(reporter, comment)[0] == 201
    assert _report(reporter, UserFactory()) == (429, "too_many_reports")


@pytest.mark.parametrize("change", ["edit", "delete", "erase"])
def test_the_evidence_survives(reporter, comment, change):
    _report(reporter, comment)
    if change == "edit":
        PostComment.objects.update(content="nothing to see")
    elif change == "delete":
        client = Client()
        client.force_login(comment.author)
        assert client.delete(f"/api/posts/comments/{comment.pk}").status_code == 204
    else:
        comment.post.delete()
    report = MemberReport.objects.get()
    assert (report.comment_snapshot, report.person) == ("first words", comment.author)


@pytest.mark.parametrize(("action", "upheld"), [("confirm_reports", True),
                                                ("dismiss_reports", False)])  # fmt: skip
def test_a_decision_reaches_the_reporter_only(reporter, author, act, action, upheld):
    _report(reporter, author)
    report = MemberReport.objects.get()
    act(action, report)
    act(action, report)
    [notification] = Notification.objects.all()
    assert notification.recipient == reporter
    assert notification.data == {"about": "person", "is_upheld": upheld}


def test_removing_a_comment_tells_its_author_why_but_not_who(reporter, author, comment, act):
    _report(reporter, comment)
    other = UserFactory()
    _report(other, comment, reason="spam")
    act("remove_comments", *MemberReport.objects.filter(reporter=reporter))
    comment.refresh_from_db()
    assert comment.is_deleted
    assert set(MemberReport.objects.values_list("status", flat=True)) == {"confirmed"}
    told = Notification.objects.values_list("recipient__username", "kind")
    assert set(told) == {
        ("the_author", "content_removed"),
        ("the_reporter", "report_decided"),
        (other.username, "report_decided"),
    }
    client = Client()
    client.force_login(author)
    response = client.get("/api/notifications/")
    body = response.content.decode()
    assert response.json()["items"][0]["reason"] == "harassment"
    assert "the_reporter" not in body and other.username not in body


def test_looking_is_not_deciding(reporter, author):
    _report(reporter, author)
    staff = UserFactory(is_staff=True)
    staff.user_permissions.set(Permission.objects.filter(codename="view_memberreport"))
    client = Client()
    client.force_login(staff)
    url = reverse("admin:moderation_memberreport_changelist")
    assert "the_author" in client.get(url).content.decode()
    client.post(url, {"action": "confirm_reports", "_selected_action": [1]})
    assert MemberReport.objects.get().status == "open"
