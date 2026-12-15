from __future__ import annotations

from dataclasses import dataclass


class UploadValidationError(ValueError):
    def __init__(self, message: str, status_code: int = 422):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class DetectedFileType:
    kind: str  # pdf | png | jpeg | webp
    mime_type: str
    extension: str


def detect_file_type(data: bytes) -> DetectedFileType:
    """Detect supported files from magic bytes, never from a filename alone."""
    if len(data) >= 5 and data[:5] == b"%PDF-":
        return DetectedFileType("pdf", "application/pdf", ".pdf")
    if len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n":
        return DetectedFileType("png", "image/png", ".png")
    if len(data) >= 3 and data[:3] == b"\xff\xd8\xff":
        return DetectedFileType("jpeg", "image/jpeg", ".jpg")
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return DetectedFileType("webp", "image/webp", ".webp")
    raise UploadValidationError(
        "Unsupported or unrecognised file. Upload a PDF, PNG, JPG/JPEG or WebP file.",
        status_code=415,
    )


def validate_upload(data: bytes, max_bytes: int) -> DetectedFileType:
    if not data:
        raise UploadValidationError("The uploaded file is empty.", status_code=422)
    if len(data) > max_bytes:
        raise UploadValidationError(
            f"File exceeds the {max_bytes // (1024 * 1024)} MB upload limit.",
            status_code=413,
        )
    return detect_file_type(data)
