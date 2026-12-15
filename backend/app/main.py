from __future__ import annotations

import hashlib
import mimetypes
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import PIPELINE_VERSION, SCHEMA_VERSION, __version__
from .config import Settings
from .database import Database
from .routers import create_foundation_router
from .pipeline import run_pipeline
from .storage import JobStore
from .validation import DetectedFileType, UploadValidationError, validate_upload


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    store = JobStore(settings.data_dir)
    foundation_db = Database(settings.data_dir, settings.database_url)
    executor = ThreadPoolExecutor(max_workers=settings.max_workers, thread_name_prefix="seatai-worker")

    app = FastAPI(
        title="SeatAI Enterprise Recognition API",
        version=__version__,
        description="Phase 1: secure upload, PDF/image classification, extraction, preprocessing and diagnostics.",
    )
    app.state.settings = settings
    app.state.store = store
    app.state.foundation_db = foundation_db
    app.state.executor = executor

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "X-API-Key", "Authorization"],
    )

    def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
        if settings.api_key and x_api_key != settings.api_key:
            raise HTTPException(status_code=401, detail="Missing or invalid X-API-Key header.")

    def get_job_or_404(job_id: str) -> dict[str, Any]:
        try:
            return store.get_job(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Layout job not found.") from exc

    def execute_job(
        job_id: str,
        source_path: Path,
        original_filename: str,
        detected: DetectedFileType,
        page_number: int,
        dpi: int,
        orientation_degrees: int | None = None,
    ) -> None:
        def progress(stage: str, percent: int, message: str, details: dict[str, Any] | None) -> None:
            store.update_job(job_id, status="running", stage=stage, progress=percent)
            store.add_diagnostic(job_id, stage, message, details)

        try:
            store.update_job(job_id, status="running", stage="starting", progress=5)
            result = run_pipeline(
                store=store,
                settings=settings,
                job_id=job_id,
                source_path=source_path,
                original_filename=original_filename,
                detected=detected,
                page_number=page_number,
                dpi=dpi,
                progress=progress,
                orientation_degrees=orientation_degrees,
            )
            store.write_result(job_id, result)
            store.update_job(job_id, status="succeeded", stage="complete", progress=100, error=None)
        except UploadValidationError as exc:
            store.add_diagnostic(job_id, "failed", str(exc), {"status_code": exc.status_code})
            store.update_job(
                job_id,
                status="failed",
                stage="failed",
                error={"message": str(exc), "status_code": exc.status_code},
            )
        except Exception as exc:  # Keep job diagnostics useful without leaking internals to clients.
            store.add_diagnostic(job_id, "failed", "Unexpected Phase 1 pipeline failure.", {"error_type": type(exc).__name__})
            store.update_job(
                job_id,
                status="failed",
                stage="failed",
                error={"message": "Phase 1 analysis failed. Check job diagnostics.", "status_code": 500},
            )

    @app.get("/api/v1/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "seatai-recognition",
            "version": __version__,
            "pipeline_version": PIPELINE_VERSION,
            "schema_version": SCHEMA_VERSION,
            "phase": 1,
            "auth_enabled": bool(settings.api_key),
            "capabilities": [
                "secure_magic_byte_upload_validation",
                "pdf_classification",
                "pdf_text_vector_extraction",
                "controlled_dpi_pdf_rendering",
                "image_exif_alpha_handling",
                "opencv_preprocessing",
                "classical_candidate_generation",
                "job_diagnostics",
                "organiser_auth",
                "venue_layout_event_persistence",
                "landing_page_publishing",
            ],
            "not_yet_implemented": ["learned_seat_detection", "ocr", "row_section_reconstruction"],
        }

    @app.post("/api/v1/layout-jobs", status_code=202, dependencies=[Depends(require_api_key)])
    async def create_layout_job(
        request: Request,
        file: UploadFile = File(...),
        page_number: int = Form(1),
        dpi: int = Form(200),
        orientation_degrees: int = Form(-1),
    ) -> JSONResponse:
        # Read with a hard cap so an oversized upload is not loaded unboundedly.
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > settings.max_upload_bytes:
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds the {settings.max_upload_bytes // (1024 * 1024)} MB upload limit.",
                )
            chunks.append(chunk)
        data = b"".join(chunks)
        try:
            detected = validate_upload(data, settings.max_upload_bytes)
        except UploadValidationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

        if orientation_degrees not in (-1, 0, 90, 180, 270):
            raise HTTPException(status_code=422, detail="orientation_degrees must be -1 (auto), 0, 90, 180 or 270.")
        original_filename = Path(file.filename or f"upload{detected.extension}").name
        metadata = {
            "original_filename": original_filename,
            "declared_content_type": file.content_type,
            "detected_kind": detected.kind,
            "detected_mime_type": detected.mime_type,
            "size_bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "page_number": page_number,
            "requested_dpi": dpi,
        }
        job = store.create_job(metadata)
        source_path = store.source_path(job["job_id"], detected.extension)
        source_path.write_bytes(data)
        store.add_diagnostic(job["job_id"], "queued", "Phase 1 layout job queued.", metadata)
        executor.submit(execute_job, job["job_id"], source_path, original_filename, detected, page_number, dpi, None if orientation_degrees < 0 else orientation_degrees)
        return JSONResponse(
            status_code=202,
            content={
                "job_id": job["job_id"],
                "status": "queued",
                "status_url": f"/api/v1/layout-jobs/{job['job_id']}",
                "result_url": f"/api/v1/layout-jobs/{job['job_id']}/result",
            },
        )

    @app.get("/api/v1/layout-jobs/{job_id}", dependencies=[Depends(require_api_key)])
    def get_layout_job(job_id: str) -> dict[str, Any]:
        job = get_job_or_404(job_id)
        return {
            **job,
            "result_url": f"/api/v1/layout-jobs/{job_id}/result" if job["status"] == "succeeded" else None,
            "artifacts": store.list_artifacts(job_id),
        }

    @app.get("/api/v1/layout-jobs/{job_id}/result", dependencies=[Depends(require_api_key)])
    def get_layout_result(job_id: str) -> dict[str, Any]:
        job = get_job_or_404(job_id)
        if job["status"] != "succeeded":
            raise HTTPException(
                status_code=409,
                detail={"message": "Result is not available yet.", "status": job["status"], "error": job.get("error")},
            )
        try:
            return store.get_result(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Layout result not found.") from exc

    @app.get("/api/v1/layout-jobs/{job_id}/artifacts/{name}", dependencies=[Depends(require_api_key)])
    def get_artifact(job_id: str, name: str) -> FileResponse:
        get_job_or_404(job_id)
        try:
            path = store.artifact_path(job_id, name)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Artifact not found.") from exc
        media_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        return FileResponse(path, media_type=media_type, filename=path.name)

    app.include_router(create_foundation_router(foundation_db))

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        # The new v10 demo is the only entry point; the old primitive
        # dashboard (index.html) must not be shown at the root URL.
        return RedirectResponse(url="/demo.html", status_code=307)

    # Serve the preserved frontend from the same origin when present.
    if settings.frontend_dir.exists():
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")

    return app


app = create_app()
