"""Tests for the NSFW scanner. The API is always httpx.MockTransport: no network, no key."""

import base64
import json
from io import BytesIO

import httpx
import pytest
from django.apps import apps
from django.db import DatabaseError
from PIL import Image

from apps.media import scanners
from apps.media.models import MediaUpload
from apps.media.scanners import nsfw
from apps.media.scanners.ai_metadata import scan_ai_metadata
from apps.media.scanners.phash import scan_phash
from apps.media.tasks import MAX_RETRIES, process_post_upload_task
from apps.media.tests.images import image_bytes
from apps.moderation.models import IntegritySignal
from apps.users.tests.factories import UserFactory

URL = "/api/media/post-uploads"

pytestmark = pytest.mark.django_db


def _answer(**flags) -> dict:
    categories = {"sexual": False, "sexual/minors": False, "violence": False, **flags}
    scores = {name: 0.98 if hit else 0.01 for name, hit in categories.items()}
    return {
        "model": nsfw.MODEL,
        "results": [
            {
                "flagged": any(categories.values()),
                "categories": categories,
                "category_scores": scores,
            }
        ],
    }


@pytest.fixture
def openai(monkeypatch, settings):
    """Turn the scanner on and answer its requests with `openai.reply`."""
    settings.OPENAI_API_KEY = "test-key"

    class OpenAI:
        requests: list[httpx.Request]
        reply = staticmethod(lambda request: httpx.Response(200, json=_answer()))

    mock = OpenAI()
    mock.requests = []

    def handle(request):
        mock.requests.append(request)
        return mock.reply(request)

    monkeypatch.setattr(
        nsfw, "_client", lambda: httpx.Client(transport=httpx.MockTransport(handle))
    )
    monkeypatch.setattr(scanners, "POST_UPLOAD_SCANNERS", [nsfw.scan_nsfw])
    # Propagating would raise the first Retry out of the task instead of running the retries.
    monkeypatch.setitem(process_post_upload_task.app.conf, "task_eager_propagates", False)
    return mock


@pytest.fixture
def process(client, fake_r2, django_capture_on_commit_callbacks):
    """Upload an image through the API, run the task, and return the final status body."""
    client.force_login(UserFactory())

    def process(data: bytes) -> dict:
        start = client.post(
            URL, {"content_type": "image/png", "size": len(data)}, content_type="application/json"
        )
        upload = MediaUpload.objects.get(pk=start.json()["id"])
        fake_r2.objects[upload.source_key] = data
        with django_capture_on_commit_callbacks(execute=True):
            client.post(f"{URL}/{upload.id}/confirm")
        return client.get(f"{URL}/{upload.id}").json()

    return process


def test_flagged_image_is_rejected_with_one_signal_and_no_files(openai, process, fake_r2):
    openai.reply = lambda request: httpx.Response(200, json=_answer(sexual=True))
    body = process(image_bytes())
    assert (body["status"], body["error_code"]) == ("failed", "nsfw_rejected")
    assert body["error_message"] == "This image isn't allowed on SenkaiHub."
    assert fake_r2.objects == {}
    assert len(openai.requests) == 1

    signal = IntegritySignal.objects.get()
    assert (signal.kind, signal.severity, signal.status) == ("nsfw", "high", "open")
    assert str(signal.upload_id) == body["id"]
    assert signal.subject_user == signal.upload.owner
    assert signal.details["flagged"] == ["sexual"]
    assert signal.details["scores"]["sexual"] == 0.98


def test_clean_image_is_ready_without_a_signal(openai, process):
    assert process(image_bytes())["status"] == "ready"
    assert not IntegritySignal.objects.exists()


def test_other_flagged_categories_do_not_reject(openai, process):
    openai.reply = lambda request: httpx.Response(200, json=_answer(violence=True))
    assert process(image_bytes())["status"] == "ready"


def test_request_holds_one_small_jpeg(openai, process):
    transparent = BytesIO()
    Image.new("RGBA", (2000, 1000), (255, 0, 0, 0)).save(transparent, "PNG")
    assert process(transparent.getvalue())["status"] == "ready"

    request = openai.requests[0]
    assert str(request.url) == "https://api.openai.com/v1/moderations"
    assert request.headers["Authorization"] == "Bearer test-key"
    payload = json.loads(request.content)
    assert payload["model"] == "omni-moderation-latest"
    [part] = payload["input"]
    prefix, encoded = part["image_url"]["url"].split(",")
    assert (part["type"], prefix) == ("image_url", "data:image/jpeg;base64")
    sent = Image.open(BytesIO(base64.b64decode(encoded)))
    assert (sent.format, sent.size) == ("JPEG", (512, 256))


def _sent_image(request) -> Image.Image:
    url = json.loads(request.content)["input"][0]["image_url"]["url"]
    return Image.open(BytesIO(base64.b64decode(url.split(",")[1])))


def _png(image: Image.Image) -> bytes:
    out = BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


@pytest.mark.parametrize(
    ("size", "published_short_side"),
    [((800, 16000), 800), ((16000, 800), 80), ((300, 40000), 122)],
)
def test_long_images_are_scanned_in_readable_tiles(openai, process, size, published_short_side):
    assert process(_png(Image.new("RGB", size, "red")))["status"] == "ready"
    sent = [_sent_image(request).size for request in openai.requests]
    assert 2 <= len(sent) <= 25
    assert all(max(tile) <= 512 for tile in sent)
    # Never a sliver: at least 250 px across, or half of what gets published.
    assert all(min(tile) >= min(250, published_short_side // 2) for tile in sent)


def test_tiles_cover_the_whole_image():
    image = Image.new("L", (800, 5000))
    image.putdata([y // 20 for y in range(5000) for _ in range(800)])
    tiles = list(nsfw._tiles(image))
    rows = [(t.getpixel((0, 0))[0], t.getpixel((0, t.height - 1))[0]) for t in tiles]
    assert (rows[0][0], rows[-1][1]) == (0, 249)
    assert all(after[0] < before[1] for before, after in zip(rows, rows[1:], strict=False))


def test_one_flagged_tile_rejects_a_long_image(openai, process, fake_r2):
    image = Image.new("RGB", (800, 16000), "white")
    image.paste("red", (0, 15000, 800, 16000))

    def reply(request):
        r, g, _ = _sent_image(request).convert("RGB").resize((1, 1)).getpixel((0, 0))
        return httpx.Response(200, json=_answer(sexual=r - g > 60))

    openai.reply = reply
    assert process(_png(image))["error_code"] == "nsfw_rejected"
    assert len(openai.requests) > 2
    assert fake_r2.objects == {}


def test_a_flagged_image_is_rejected_even_if_the_signal_is_not_saved(
    openai, process, fake_r2, monkeypatch
):
    def fails(**kwargs):
        raise DatabaseError("down")

    monkeypatch.setattr(nsfw, "record_signal", fails)
    openai.reply = lambda request: httpx.Response(200, json=_answer(sexual=True))
    body = process(image_bytes())
    assert (body["status"], body["error_code"]) == ("failed", "nsfw_rejected")
    assert fake_r2.objects == {}


def test_16_bit_grayscale_is_scanned_and_published_with_its_real_tones(openai, process, fake_r2):
    body = process(_png(Image.new("I;16", (2100, 3000), 128 * 256)))
    assert body["status"] == "ready"
    upload = MediaUpload.objects.get(pk=body["id"])
    published = Image.open(BytesIO(fake_r2.objects[upload.result_key]))
    for image in (_sent_image(openai.requests[0]), published):
        assert abs(image.convert("L").getpixel((10, 10)) - 128) <= 3


def _timeout(request):
    raise httpx.ReadTimeout("slow", request=request)


def _refused(request):
    raise httpx.ConnectError("down", request=request)


@pytest.mark.parametrize(
    "reply",
    [
        _timeout,
        _refused,
        lambda request: httpx.Response(503),
        lambda request: httpx.Response(429),
        lambda request: httpx.Response(401),
        lambda request: httpx.Response(200, text="<html>"),
        lambda request: httpx.Response(200, json={"results": []}),
        lambda request: httpx.Response(200, json={"results": [{"categories": {}}]}),
    ],
    ids=["timeout", "refused", "503", "429", "bad-key", "not-json", "no-result", "no-category"],
)
def test_no_verdict_on_any_attempt_fails_closed(openai, process, fake_r2, reply):
    openai.reply = reply
    body = process(image_bytes())
    assert (body["status"], body["error_code"]) == ("failed", "scan_unavailable")
    assert body["error_message"] == "We couldn't check this image. Try again."
    assert len(openai.requests) == MAX_RETRIES + 1
    assert fake_r2.objects == {}
    assert not IntegritySignal.objects.exists()


def test_a_retry_that_gets_an_answer_recovers(openai, process):
    openai.reply = lambda request: (
        httpx.Response(503) if len(openai.requests) == 1 else httpx.Response(200, json=_answer())
    )
    assert process(image_bytes((1000, 800)))["status"] == "ready"
    assert len(openai.requests) == 2


@pytest.mark.parametrize("enabled", [True, False])
def test_the_setting_decides_whether_the_scanner_is_registered(monkeypatch, settings, enabled):
    registered = []
    monkeypatch.setattr(scanners, "POST_UPLOAD_SCANNERS", registered)
    settings.MEDIA_NSFW_SCAN_ENABLED = enabled
    config = apps.get_app_config("media")
    config.ready()
    config.ready()
    assert registered == [*([nsfw.scan_nsfw] if enabled else []), scan_ai_metadata, scan_phash]


def test_tests_never_call_openai_by_default():
    assert [scan_ai_metadata, scan_phash] == scanners.POST_UPLOAD_SCANNERS


def test_the_client_has_a_timeout():
    with nsfw._client() as client:
        assert client.timeout == httpx.Timeout(10)
