from __future__ import annotations

import hashlib

import cv2
import numpy as np
from pathlib import Path
from typing import Any, Callable

from . import PIPELINE_VERSION, SCHEMA_VERSION
from .config import Settings
from .image_pipeline import analyse_rgb_image, decode_image
from .pdf_pipeline import analyse_pdf
from .recognition import build_recognised_layout
from .storage import JobStore, utc_now
from .validation import DetectedFileType, UploadValidationError

ProgressCallback = Callable[[str, int, str, dict[str, Any] | None], None]

PHASE1_LIMITATIONS = [
    "Recognition uses uploaded-file geometry, repeated-symbol filtering and embedded PDF text where available; it is not yet a trained production detector/OCR model.",
    "Low-score recognised seats remain in the review queue and should be corrected before booking use.",
    "Labels without embedded PDF text are unknown; display codes are inferred positions only.",
    "Recognition scores are ranking scores, not calibrated confidence values.",
]


def run_pipeline(
    *,
    store: JobStore,
    settings: Settings,
    job_id: str,
    source_path: Path,
    original_filename: str,
    detected: DetectedFileType,
    page_number: int,
    dpi: int,
    progress: ProgressCallback,
    orientation_degrees: int | None = None,
) -> dict[str, Any]:
    data = source_path.read_bytes()
    sha256 = hashlib.sha256(data).hexdigest()
    artifact_dir = store.artifact_dir(job_id)
    warnings: list[str] = []

    progress("validation", 10, "Validated file signature and size.", {"detected_kind": detected.kind})

    if detected.kind == "pdf":
        progress("pdf_extraction", 25, "Extracting embedded PDF text/vector evidence and rendering page.", None)
        pdf_result = analyse_pdf(
            source_path,
            page_number=page_number,
            requested_dpi=dpi,
            max_pages=settings.max_pdf_pages,
            max_render_pixels=settings.max_render_pixels,
            artifact_dir=artifact_dir,
        )
        progress(
            "classification",
            70,
            f"Classified PDF page as {pdf_result['classification']['kind']}.",
            pdf_result["classification"]["evidence"],
        )
        image_analysis = pdf_result.pop("image_analysis")
        recognition_rgb = pdf_result.pop("_rgb")
        recognition_scale = pdf_result["render"]["scale_px_per_pt"]
        source = {
            "original_filename": original_filename,
            "sha256": sha256,
            "size_bytes": len(data),
            "detected_kind": detected.kind,
            "mime_type": detected.mime_type,
            "page_number": pdf_result["page_number"],
            "page_count": pdf_result["page_count"],
            "page": pdf_result["page"],
            "render": pdf_result["render"],
        }
        classification = pdf_result["classification"]
        extraction = pdf_result["extraction"]
        coordinate_spaces = {
            "source": {
                "name": "pdf_points_top_left",
                "width": pdf_result["page"]["width_pt"],
                "height": pdf_result["page"]["height_pt"],
                "unit": "pt",
            },
            "rendered": {
                "name": "rendered_pixels_top_left",
                "width": pdf_result["render"]["width_px"],
                "height": pdf_result["render"]["height_px"],
                "unit": "px",
                "transform_from_source": pdf_result["render"]["transform"],
                "scale_px_per_pt": pdf_result["render"]["scale_px_per_pt"],
            },
        }
    else:
        progress("image_decode", 25, "Decoding image, applying EXIF orientation and compositing alpha.", None)
        rgb, image_metadata = decode_image(data, detected.kind, settings.max_image_pixels)
        recognition_rgb = rgb
        recognition_scale = 1.0
        progress("preprocessing", 45, "Running OpenCV preprocessing and classical candidate generation.", None)
        image_analysis = analyse_rgb_image(rgb, artifact_dir, prefix="image")
        for candidate in image_analysis["classical_candidates"]:
            candidate["source_geometry"] = {
                "coordinate_space": "source_pixels_top_left_after_exif_orientation",
                "bbox": candidate["bbox"],
                "centre": candidate["centre"],
            }
        source = {
            "original_filename": original_filename,
            "sha256": sha256,
            "size_bytes": len(data),
            "detected_kind": detected.kind,
            "mime_type": detected.mime_type,
            "page_number": 1,
            "page_count": 1,
            "image": image_metadata,
        }
        classification = {
            "kind": "raster_image",
            "representation_level": "unknown",
            "reasons": ["Uploaded file is a raster image; representation level requires Phase 2 detection."],
            "evidence": {
                "width": image_metadata["width"],
                "height": image_metadata["height"],
                "classical_candidates": len(image_analysis["classical_candidates"]),
            },
        }
        extraction = {
            "counts": {"characters": 0, "words": 0, "rectangles": 0, "lines": 0, "curves": 0, "images": 1},
            "truncated": {},
            "characters": [],
            "words": [],
            "rectangles": [],
            "lines": [],
            "curves": [],
            "images": [],
        }
        coordinate_spaces = {
            "source": {
                "name": "source_pixels_top_left_after_exif_orientation",
                "width": image_metadata["width"],
                "height": image_metadata["height"],
                "unit": "px",
            },
            "rendered": {
                "name": "source_pixels_top_left_after_exif_orientation",
                "width": image_metadata["width"],
                "height": image_metadata["height"],
                "unit": "px",
                "transform_from_source": "identity after EXIF orientation",
            },
        }

    quality = image_analysis["quality"]
    if quality.get("low_resolution_warning"):
        warnings.append("Source render/image is below 800×600; small seat symbols and labels may not be recoverable.")
    if quality.get("possible_blur_warning"):
        warnings.append("Image may be blurred based on Laplacian variance; verify source quality.")
    if not image_analysis["classical_candidates"]:
        warnings.append("No classical symbol candidates passed Phase 1 filters. This is not proof that no seats exist.")

    progress("seat_recognition", 78, "Recognising repeated seat symbols and reconstructing rows/sections from the uploaded file.", None)
    recognised_layout = build_recognised_layout(
        rgb=recognition_rgb,
        extraction=extraction,
        render_scale=recognition_scale,
        original_filename=original_filename,
        forced_orientation_degrees=orientation_degrees,
    )
    orientation = recognised_layout.get("orientation_degrees_applied", 0)
    oriented_rgb = np.rot90(recognition_rgb, k=-(orientation // 90)) if orientation else recognition_rgb
    cv2.imwrite(
        str(artifact_dir / "recognised_source.png"),
        cv2.cvtColor(np.ascontiguousarray(oriented_rgb), cv2.COLOR_RGB2BGR),
    )
    progress(
        "candidate_generation",
        85,
        f"Generated {len(image_analysis['classical_candidates'])} classical candidate(s).",
        image_analysis["candidate_diagnostics"],
    )

    result = {
        "schema_version": SCHEMA_VERSION,
        "pipeline_version": PIPELINE_VERSION,
        "job_id": job_id,
        "status": "succeeded",
        "completed_at": utc_now(),
        "source": source,
        "classification": classification,
        "coordinate_spaces": coordinate_spaces,
        "extraction": extraction,
        "preprocessing": image_analysis["preprocessing"],
        "quality": quality,
        "classical_candidates": image_analysis["classical_candidates"],
        "recognised_layout": recognised_layout,
        "candidate_diagnostics": image_analysis["candidate_diagnostics"],
        "artifacts": store.list_artifacts(job_id),
        "warnings": warnings,
        "limitations": PHASE1_LIMITATIONS,
        "next_phase": "Review low-score seats, configure tiers/prices, then integrate trained detector/OCR for production accuracy.",
    }
    progress("complete", 100, "Phase 1 analysis complete.", {"warnings": warnings})
    return result
