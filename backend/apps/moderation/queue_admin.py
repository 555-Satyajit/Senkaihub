"""The admin integrity queue: one screen to review every post with open signals."""

from urllib.parse import urlencode

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.views.decorators.http import require_http_methods

from apps.posts.models import Post
from apps.posts.reverse_image import reverse_image_links
from common.errors import RuleViolation

from .models import IntegritySignal, Strike
from .queue_services import QueueAction, decide_post, evidence_token, suggested_strike_reason
from .selectors import open_signal_counts, review_queue
from .services import MAX_RESOLUTION_NOTE

PAGE_SIZE = 25
CHANGE_PERMISSION = "moderation.change_integritysignal"
STRIKE_PERMISSION = "moderation.add_strike"
VIEW_PERMISSION = "moderation.view_integritysignal"
FILTERS = {
    "kind": IntegritySignal.Kind,
    "severity": IntegritySignal.Severity,
    "apex_status": Post.ApexStatus,
}
DONE = {
    QueueAction.DISMISS: "Dismissed {n} signal(s)",
    QueueAction.CONFIRM: "Confirmed {n} signal(s)",
    QueueAction.HOLD: "Kept {n} signal(s) open",
    QueueAction.STRIKE: "Confirmed {n} signal(s) and gave the author a strike",
}


class DecisionForm(forms.Form):
    post_id = forms.IntegerField()
    action = forms.ChoiceField(choices=QueueAction.choices)
    note = forms.CharField(max_length=MAX_RESOLUTION_NOTE, required=False)
    strike_reason = forms.ChoiceField(choices=Strike.Reason.choices, required=False)


def _decide(request) -> None:
    form = DecisionForm(request.POST)
    if not form.is_valid():
        errors = " ".join(error for field in form.errors.values() for error in field)
        messages.error(request, f"Nothing was changed. {errors}")
        return
    data = form.cleaned_data
    if data["action"] == QueueAction.STRIKE and not request.user.has_perm(STRIKE_PERMISSION):
        raise PermissionDenied
    try:
        post, count = decide_post(
            data["post_id"],
            data["action"],
            by=request.user,
            seen_evidence=request.POST.getlist("evidence"),
            note=data["note"],
            strike_reason=data["strike_reason"],
        )
    except RuleViolation as exc:
        messages.error(request, exc.message)
        return
    done = DONE[QueueAction(data["action"])].format(n=count)
    messages.success(request, f'{done}. "{post.title}" is now {post.apex_status}.')


@require_http_methods(["GET", "POST"])
def integrity_queue_view(request):
    """List posts to review (GET) or apply one decision (POST). Wrap with admin_site.admin_view."""
    can_decide = request.user.has_perm(CHANGE_PERMISSION)
    if not can_decide and (request.method == "POST" or not request.user.has_perm(VIEW_PERMISSION)):
        raise PermissionDenied

    if request.method == "POST":
        _decide(request)
        return HttpResponseRedirect(request.get_full_path())

    active = {
        name: value
        for name, choices in FILTERS.items()
        if (value := request.GET.get(name, "")) in choices.values
    }
    page = Paginator(review_queue(**active), PAGE_SIZE).get_page(request.GET.get("page"))
    context = {
        **admin.site.each_context(request),
        "title": "Integrity queue",
        "page_obj": page,
        "rows": [
            {
                "post": post,
                "reverse_links": reverse_image_links(post.image_url),
                "evidence": [evidence_token(signal) for signal in post.open_signals],
                "strike_reason": suggested_strike_reason(post.open_signals, post),
            }
            for post in page
        ],
        "filters": [
            {
                "name": name,
                "label": name.replace("_", " ").capitalize(),
                "choices": choices.choices,
                "value": active.get(name, ""),
            }
            for name, choices in FILTERS.items()
        ],
        "filter_query": urlencode(active),
        "can_decide": can_decide,
        "can_strike": can_decide and request.user.has_perm(STRIKE_PERMISSION),
        "strike_reasons": Strike.Reason.choices,
        # These are about a user, so no post in the list below carries them.
        "strike_limit_count": open_signal_counts().get(IntegritySignal.Kind.STRIKE_LIMIT, 0),
        "can_view_reports": request.user.has_perm("moderation.view_report"),
        "max_note": MAX_RESOLUTION_NOTE,
    }
    return TemplateResponse(request, "admin/moderation/queue.html", context)
