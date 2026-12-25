"""The admin integrity queue: one screen to review posts with open signals or a pending proof."""

import logging
from urllib.parse import urlencode

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.views.decorators.http import require_http_methods

from apps.media import storage
from apps.media.models import MediaUpload
from apps.posts.models import OriginalProof, Post
from apps.posts.proof_services import review_proof
from apps.posts.reverse_image import reverse_image_links
from common.errors import RuleViolation

from .models import IntegritySignal, Strike
from .queue_services import QueueAction, decide_post, evidence_token, suggested_strike_reason
from .selectors import PROOF_KIND, open_signal_counts, review_queue
from .services import MAX_RESOLUTION_NOTE

logger = logging.getLogger(__name__)

PAGE_SIZE = 25
PROOF_LINK_SECONDS = 5 * 60
CHANGE_PERMISSION = "moderation.change_integritysignal"
STRIKE_PERMISSION = "moderation.add_strike"
VIEW_PERMISSION = "moderation.view_integritysignal"
FILTERS = {
    "kind": [*IntegritySignal.Kind.choices, (PROOF_KIND, "Proof")],
    "severity": IntegritySignal.Severity.choices,
    "apex_status": Post.ApexStatus.choices,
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


class ProofForm(forms.Form):
    proof_id = forms.IntegerField()
    verdict = forms.ChoiceField(choices=[("approve", "Approve"), ("reject", "Reject")])


def _review_proof(request) -> None:
    form = ProofForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Nothing was changed. Choose Approve or Reject.")
        return
    approve = form.cleaned_data["verdict"] == "approve"
    try:
        proof = review_proof(form.cleaned_data["proof_id"], approve=approve, by=request.user)
    except RuleViolation as exc:
        messages.error(request, exc.message)
        return
    done = "is now Verified OC" if approve else "was not verified; its proof files are deleted"
    messages.success(request, f'"{proof.post.title}" {done}.')


def _proof_image(upload: MediaUpload) -> dict | None:
    """Links to one proof image that stop working after a few minutes."""
    try:
        return {
            "thumb": storage.presigned_private_url(upload.thumb_key, expires_in=PROOF_LINK_SECONDS),
            "full": storage.presigned_private_url(upload.result_key, expires_in=PROOF_LINK_SECONDS),
            "generator": (upload.ai_metadata or {}).get("generator", ""),
        }
    except storage.STORAGE_ERRORS:
        logger.exception("Could not link to proof upload %s", upload.pk)
        return None


def _proof_row(post: Post, can_decide: bool) -> dict | None:
    """The post's pending proof. Only admins who can decide on it get links to the images."""
    if not post.pending_proofs:
        return None
    proof: OriginalProof = post.pending_proofs[0]
    uploads = list(proof.uploads.all())
    images = [image for upload in uploads if (image := _proof_image(upload))] if can_decide else []
    return {"proof": proof, "count": len(uploads), "images": images}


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
        if "proof_id" in request.POST:
            _review_proof(request)
        else:
            _decide(request)
        return HttpResponseRedirect(request.get_full_path())

    active = {
        name: value
        for name, choices in FILTERS.items()
        if (value := request.GET.get(name, "")) in dict(choices)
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
                "proof": _proof_row(post, can_decide),
                "evidence": [evidence_token(signal) for signal in post.open_signals],
                "strike_reason": suggested_strike_reason(post.open_signals, post),
            }
            for post in page
        ],
        "filters": [
            {
                "name": name,
                "label": name.replace("_", " ").capitalize(),
                "choices": choices,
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
