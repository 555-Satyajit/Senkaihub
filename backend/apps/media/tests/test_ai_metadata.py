"""Tests for the AI-metadata scanner. The files are built here; none is a real AI image."""

import json
import struct
from io import BytesIO

import pytest
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from apps.media import images, services
from apps.media.models import MediaUpload
from apps.media.scanners.ai_metadata import detect_ai_metadata, scan_ai_metadata
from apps.media.tests.images import image_bytes
from apps.moderation.models import IntegritySignal
from apps.users.tests.factories import UserFactory

SD_TEXT = "1girl, secret prompt\nNegative prompt: hands\nSteps: 20, Sampler: Euler a, Seed: 1"
NOVELAI_COMMENT = json.dumps({"steps": 28, "sampler": "k_euler", "prompt": "secret prompt"})


def _png(texts=(), compressed=False) -> bytes:
    info = PngInfo()
    for key, value in texts:
        info.add_itxt(key, value, zip=compressed)
    out = BytesIO()
    Image.new("RGB", (900, 700), "red").save(out, "PNG", pnginfo=info)
    return out.getvalue()


def _with_exif(fmt="JPEG", *, description=None, comment=None, orientation=None) -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "Canon"
    if orientation:
        exif[0x0112] = orientation
    if description:
        exif[0x010E] = description
    if comment:
        exif.get_ifd(0x8769)[0x9286] = comment
    out = BytesIO()
    Image.new("RGB", (900, 700), "red").save(out, fmt, exif=exif.tobytes())
    return out.getvalue()


def _with_c2pa(source_type: str) -> bytes:
    """A JPEG with a C2PA-like APP11 segment naming this digitalSourceType."""
    jpeg = image_bytes((900, 700))
    uri = f"http://cv.iptc.org/newscodes/digitalsourcetype/{source_type}"
    body = b"JP\x00\x01jumbc2pa" + uri.encode()
    return jpeg[:2] + b"\xff\xeb" + struct.pack(">H", len(body) + 2) + body + jpeg[2:]


def _detect(data: bytes):
    return detect_ai_metadata(data, images.open_image(data).copy())


@pytest.mark.parametrize(
    ("data", "generator", "evidence"),
    [
        (_png([("parameters", SD_TEXT)]), "Stable Diffusion WebUI", ["png:parameters"]),
        (
            _png([("prompt", '{"3": {}}'), ("workflow", "{}")]),
            "ComfyUI",
            ["png:prompt", "png:workflow"],
        ),
        (_png([("Software", "NovelAI")]), "NovelAI", ["png:Software"]),
        (_png([("Comment", NOVELAI_COMMENT)]), "NovelAI", ["png:Comment"]),
        (_with_exif(description=SD_TEXT), "Stable Diffusion WebUI", ["exif:ImageDescription"]),
        (
            _with_exif(comment=b"ASCII\0\0\0" + SD_TEXT.encode()),
            "Stable Diffusion WebUI",
            ["exif:UserComment"],
        ),
        (
            _with_exif(comment=b"UNICODE\0" + SD_TEXT.encode("utf-16-be"), orientation=6),
            "Stable Diffusion WebUI",
            ["exif:UserComment"],
        ),
        (
            _with_exif("WEBP", comment=b"UNICODE\0" + SD_TEXT.encode("utf-16-le")),
            "Stable Diffusion WebUI",
            ["exif:UserComment"],
        ),
        (
            _with_c2pa("trainedAlgorithmicMedia"),
            "Unnamed AI generator",
            ["iptc:trainedAlgorithmicMedia"],
        ),
        (
            _png([("XML:com.adobe.xmp", "<x>trainedAlgorithmicMedia</x>")], compressed=True),
            "Unnamed AI generator",
            ["iptc:trainedAlgorithmicMedia"],
        ),
    ],
)
def test_detects_each_kind_of_evidence(data, generator, evidence):
    result = _detect(data)
    assert result == {"generator": generator, "evidence": evidence, "assisted": False}


def test_ai_edited_photos_are_marked_as_assisted():
    result = _detect(_with_c2pa("compositeWithTrainedAlgorithmicMedia"))
    assert result["assisted"] is True
    assert result["evidence"] == ["iptc:compositeWithTrainedAlgorithmicMedia"]


@pytest.mark.parametrize(
    "data",
    [
        _png(),
        _png([("Software", "Adobe Photoshop"), ("Comment", "drawn by me"), ("Title", "Steps")]),
        _png([("Comment", "[1, 2]")]),
        image_bytes((900, 700), exif_make="Canon"),
        _with_exif(description="Steps: up the hill", comment=b"ASCII\0\0\0my holiday"),
        _with_c2pa("digitalCapture"),
    ],
)
def test_ordinary_files_are_not_flagged(data):
    assert _detect(data) is None


def test_broken_exif_does_not_hide_other_evidence():
    image = images.open_image(_png([("parameters", SD_TEXT)]))
    image.info["exif"] = b"Exif\0\0broken"
    assert detect_ai_metadata(b"", image)["evidence"] == ["png:parameters"]


@pytest.fixture
def upload(fake_r2):
    row = MediaUpload.objects.create(
        owner=UserFactory(),
        kind=MediaUpload.Kind.POST,
        status=MediaUpload.Status.PROCESSING,
        content_type="image/png",
        source_key="uploads/posts/1/a",
    )
    fake_r2.objects[row.source_key] = _png([("parameters", SD_TEXT)])
    return row


@pytest.mark.django_db
def test_a_detected_upload_is_ready_flagged_and_signalled(client, upload):
    services.process_post_upload(upload.pk)
    client.force_login(upload.owner)
    body = client.get(f"/api/media/post-uploads/{upload.pk}").json()
    assert (body["status"], body["ai_metadata_detected"]) == ("ready", True)

    signal = IntegritySignal.objects.get()
    assert (signal.kind, signal.severity, signal.status) == ("ai_metadata", "medium", "open")
    assert (signal.upload, signal.subject_user, signal.post) == (upload, upload.owner, None)
    upload.refresh_from_db()
    assert signal.details == upload.ai_metadata
    assert "secret" not in json.dumps(signal.details)


@pytest.mark.django_db
def test_scanning_twice_records_one_signal(upload):
    data = _png([("parameters", SD_TEXT)])
    for _ in range(2):
        scan_ai_metadata(upload, data, images.open_image(data))
    assert IntegritySignal.objects.count() == 1


@pytest.mark.django_db
def test_a_clean_upload_records_nothing(upload, fake_r2):
    fake_r2.objects[upload.source_key] = _png()
    services.process_post_upload(upload.pk)
    upload.refresh_from_db()
    assert (upload.status, upload.ai_metadata) == ("ready", None)
    assert not IntegritySignal.objects.exists()
