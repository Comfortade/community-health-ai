"""Private local upload validation tests."""

import io
import stat
import wave

import pytest
from app.models.enums import EvidenceModality
from app.services.storage import (
    PrivateFileStorage,
    UploadTooLargeError,
    UploadValidationError,
)
from PIL import Image


def make_png() -> bytes:
    """Return a valid small PNG image."""
    output = io.BytesIO()
    Image.new("RGB", (2, 2), color="red").save(output, format="PNG")
    return output.getvalue()


def make_wav() -> bytes:
    """Return a valid short WAV upload."""
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8000)
        audio.writeframes(b"\x00\x00" * 8)
    return output.getvalue()


def make_jpeg() -> bytes:
    """Return a valid JPEG used to exercise extension/content mismatch checks."""
    output = io.BytesIO()
    Image.new("RGB", (2, 2), color="blue").save(output, format="JPEG")
    return output.getvalue()


def test_image_upload_is_reencoded_without_metadata_and_stored_privately(tmp_path) -> None:
    storage = PrivateFileStorage(tmp_path / "uploads")
    image_data = make_png()

    stored = storage.store_bytes(
        filename="../../patient.png",
        data=image_data,
        modality=EvidenceModality.IMAGE,
        max_bytes=1024,
    )

    stored_path = tmp_path / "uploads" / stored.reference
    assert stored_path.is_file()
    assert stored_path.name != "patient.png"
    assert stat.S_IMODE(stored_path.stat().st_mode) == 0o600
    assert stat.S_IMODE(stored_path.parent.stat().st_mode) == 0o700
    with Image.open(stored_path) as saved_image:
        assert saved_image.format == "PNG"
        assert not saved_image.getexif()


def test_audio_upload_checks_content_signature(tmp_path) -> None:
    storage = PrivateFileStorage(tmp_path / "uploads")

    stored = storage.store_bytes(
        filename="voice.wav",
        data=make_wav(),
        modality=EvidenceModality.AUDIO,
        max_bytes=1024,
    )

    assert stored.media_type == "audio/wav"
    assert (tmp_path / "uploads" / stored.reference).read_bytes() == make_wav()


@pytest.mark.parametrize(
    ("filename", "payload", "media_type"),
    [
        ("recording.m4a", b"\x00\x00\x00\x18ftypM4A \x00\x00", "audio/mp4"),
        ("recording.webm", b"\x1aE\xdf\xa3synthetic", "audio/webm"),
    ],
)
def test_audio_upload_accepts_safari_and_chrome_containers(
    tmp_path, filename: str, payload: bytes, media_type: str
) -> None:
    storage = PrivateFileStorage(tmp_path / "uploads")
    stored = storage.store_bytes(
        filename=filename, data=payload, modality=EvidenceModality.AUDIO, max_bytes=1024
    )
    assert stored.media_type == media_type


def test_upload_rejects_extension_content_mismatch(tmp_path) -> None:
    storage = PrivateFileStorage(tmp_path / "uploads")

    with pytest.raises(UploadValidationError, match="does not match"):
        storage.store_bytes(
            filename="not-really.png",
            data=make_jpeg(),
            modality=EvidenceModality.IMAGE,
            max_bytes=1024,
        )


def test_upload_rejects_unsupported_extension(tmp_path) -> None:
    storage = PrivateFileStorage(tmp_path / "uploads")

    with pytest.raises(UploadValidationError, match="unsupported"):
        storage.store_bytes(
            filename="payload.txt",
            data=b"text",
            modality=EvidenceModality.AUDIO,
            max_bytes=1024,
        )


def test_upload_enforces_configured_size_limit(tmp_path) -> None:
    storage = PrivateFileStorage(tmp_path / "uploads")

    with pytest.raises(UploadTooLargeError):
        storage.store_bytes(
            filename="voice.wav",
            data=make_wav(),
            modality=EvidenceModality.AUDIO,
            max_bytes=3,
        )


def test_remove_rejects_path_traversal_reference(tmp_path) -> None:
    storage = PrivateFileStorage(tmp_path / "uploads")

    with pytest.raises(UploadValidationError, match="invalid private file reference"):
        storage.remove("../outside.wav")
