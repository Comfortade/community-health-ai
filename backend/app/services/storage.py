"""Private local storage for validated demonstration evidence uploads."""

from __future__ import annotations

import io
import os
import uuid
import warnings
import wave
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

from app.models.enums import EvidenceModality

IMAGE_FORMATS = {
    ".jpg": ("JPEG", "image/jpeg"),
    ".jpeg": ("JPEG", "image/jpeg"),
    ".png": ("PNG", "image/png"),
    ".webp": ("WEBP", "image/webp"),
}
AUDIO_FORMATS = {
    ".flac": ("FLAC", "audio/flac"),
    ".m4a": ("MP4", "audio/mp4"),
    ".mp3": ("MP3", "audio/mpeg"),
    ".ogg": ("OGG", "audio/ogg"),
    ".opus": ("OGG", "audio/ogg"),
    ".webm": ("WEBM", "audio/webm"),
    ".wav": ("WAV", "audio/wav"),
}


class UploadValidationError(ValueError):
    """Raised when an upload is empty, unsupported or inconsistent with its bytes."""


class UploadTooLargeError(UploadValidationError):
    """Raised when the upload exceeds the configured byte limit."""


@dataclass(frozen=True)
class StoredFile:
    """Opaque private file reference and verified metadata."""

    reference: str
    media_type: str
    size_bytes: int


class PrivateFileStorage:
    """Store uploads below a private root using generated, traversal-safe names."""

    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.chmod(self.root, 0o700)

    def store_bytes(
        self,
        *,
        filename: str | None,
        data: bytes,
        modality: EvidenceModality,
        max_bytes: int,
    ) -> StoredFile:
        """Validate bytes and persist an audio/image file with private permissions."""
        if not data:
            raise UploadValidationError("uploaded file is empty")
        if len(data) > max_bytes:
            raise UploadTooLargeError("uploaded file exceeds the configured size limit")
        if not filename:
            raise UploadValidationError("a supported filename extension is required")

        suffix = Path(filename).suffix.lower()
        if modality is EvidenceModality.IMAGE:
            expected = IMAGE_FORMATS.get(suffix)
            if expected is None:
                raise UploadValidationError("unsupported image extension")
            payload, media_type = self._sanitize_image(data, expected)
        elif modality is EvidenceModality.AUDIO:
            expected = AUDIO_FORMATS.get(suffix)
            if expected is None:
                raise UploadValidationError("unsupported audio extension")
            media_type = self._validate_audio(data, expected[0])
            payload = data
        else:
            raise UploadValidationError("only audio and image files may be uploaded")

        if len(payload) > max_bytes:
            raise UploadTooLargeError("processed file exceeds the configured size limit")

        reference = f"{uuid.uuid4().hex}{suffix}"
        destination = (self.root / reference).resolve()
        if destination.parent != self.root:
            raise UploadValidationError("invalid generated file reference")

        file_descriptor = os.open(
            destination,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )
        try:
            with os.fdopen(file_descriptor, "wb") as stored_file:
                stored_file.write(payload)
        except Exception:
            destination.unlink(missing_ok=True)
            raise

        return StoredFile(reference=reference, media_type=media_type, size_bytes=len(payload))

    def remove(self, reference: str) -> None:
        """Remove a stored upload only when the reference is a direct child key."""
        candidate = (self.root / reference).resolve()
        if candidate.parent != self.root or candidate.name != reference:
            raise UploadValidationError("invalid private file reference")
        candidate.unlink(missing_ok=True)

    def resolve_for_read(self, reference: str) -> Path:
        """Resolve an opaque upload key without allowing traversal or root escape."""
        candidate = (self.root / reference).resolve()
        if candidate.parent != self.root or candidate.name != reference or not candidate.is_file():
            raise UploadValidationError("private evidence file is unavailable")
        return candidate

    @staticmethod
    def _sanitize_image(data: bytes, expected: tuple[str, str]) -> tuple[bytes, str]:
        expected_format, media_type = expected
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(io.BytesIO(data)) as image:
                    if image.format != expected_format:
                        raise UploadValidationError("file content does not match its extension")
                    image.load()
                    cleaned = ImageOps.exif_transpose(image)
                    if expected_format == "JPEG" and cleaned.mode not in {"RGB", "L"}:
                        cleaned = cleaned.convert("RGB")
                    output = io.BytesIO()
                    cleaned.save(output, format=expected_format, exif=b"")
        except UploadValidationError:
            raise
        except (
            Image.DecompressionBombError,
            Image.DecompressionBombWarning,
            OSError,
            ValueError,
        ) as exc:
            raise UploadValidationError("image content is invalid or unsafe") from exc
        return output.getvalue(), media_type

    @staticmethod
    def _validate_audio(data: bytes, expected_format: str) -> str:
        """Identify common audio containers from content rather than client MIME."""
        if expected_format == "WAV":
            try:
                with wave.open(io.BytesIO(data), "rb") as audio:
                    if audio.getnframes() <= 0 or audio.getnchannels() <= 0:
                        raise UploadValidationError("WAV audio has no usable frames")
            except (wave.Error, EOFError) as exc:
                raise UploadValidationError("WAV content is invalid") from exc
            return "audio/wav"
        if expected_format == "FLAC" and data.startswith(b"fLaC"):
            return "audio/flac"
        if expected_format == "OGG" and data.startswith(b"OggS"):
            return "audio/ogg"
        if expected_format == "MP4" and len(data) >= 12 and data[4:8] == b"ftyp":
            return "audio/mp4"
        if expected_format == "WEBM" and data.startswith(b"\x1aE\xdf\xa3"):
            return "audio/webm"
        if expected_format == "MP3" and (
            data.startswith(b"ID3")
            or (len(data) >= 2 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0)
        ):
            return "audio/mpeg"
        raise UploadValidationError("audio content does not match its extension")
