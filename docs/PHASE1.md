# SeatAI Enterprise Phase 1 — Technical Notes

## API

### Health

```http
GET /api/v1/health
```

Returns service version, pipeline version, schema version, capabilities and explicitly unimplemented capabilities.

### Create a layout job

```http
POST /api/v1/layout-jobs
Content-Type: multipart/form-data

file=<PDF/PNG/JPG/WebP>
page_number=1
dpi=200
```

Returns HTTP 202:

```json
{
  "job_id": "...",
  "status": "queued",
  "status_url": "/api/v1/layout-jobs/...",
  "result_url": "/api/v1/layout-jobs/.../result"
}
```

### Poll job status

```http
GET /api/v1/layout-jobs/{job_id}
```

Status values: `queued`, `running`, `succeeded`, `failed`.

The response includes stage, progress, metadata, diagnostics, error information and artifacts.

### Get result

```http
GET /api/v1/layout-jobs/{job_id}/result
```

Returns HTTP 409 until the job succeeds.

### Download artifact

```http
GET /api/v1/layout-jobs/{job_id}/artifacts/{name}
```

Artifacts include normalised/rendered image, enhanced grayscale image, combined mask and candidate overlay.

## Result schema highlights

```json
{
  "schema_version": "1.0",
  "pipeline_version": "phase1-1.0.0",
  "job_id": "...",
  "status": "succeeded",
  "source": {
    "original_filename": "layout.pdf",
    "sha256": "...",
    "detected_kind": "pdf",
    "page_number": 1,
    "page_count": 1
  },
  "classification": {
    "kind": "vector_text",
    "representation_level": "individual_symbol_candidate",
    "reasons": [],
    "evidence": {}
  },
  "coordinate_spaces": {},
  "extraction": {
    "counts": {},
    "characters": [],
    "words": [],
    "rectangles": [],
    "lines": [],
    "curves": [],
    "images": []
  },
  "preprocessing": {},
  "quality": {},
  "classical_candidates": [],
  "candidate_diagnostics": {},
  "artifacts": [],
  "warnings": [],
  "limitations": []
}
```

## Coordinate systems

- PDF extraction uses pdfplumber coordinates: PDF points, top-left origin.
- PDF rendering records `scale_px_per_pt` and effective DPI.
- Classical candidates from a rendered PDF include both rendered-pixel geometry and mapped PDF-point `source_geometry`.
- Raster images use source pixels after EXIF orientation.
- Original source dimensions, page dimensions, rotation, mediabox and cropbox are retained where available.

## Security controls in Phase 1

- Magic-byte file-type detection
- Upload byte limit enforced while streaming the multipart file
- Decoded-image pixel limit
- PDF page-count limit
- PDF render pixel budget
- UUID job identifiers
- Artifact path-traversal protection
- Optional API key via `SEATAI_API_KEY`
- Configurable CORS origins

Still required before production exposure:

- Real user authentication and tenant isolation
- Malware scanning
- PDF worker sandboxing and CPU/memory/time limits per job
- Rate limiting
- Durable database/object storage
- Retention and deletion policy
- Audit logging

## Storage boundary

Phase 1 stores jobs under:

```text
data/jobs/{job_id}/
  source.pdf|source.png|source.jpg|source.webp
  job.json
  result.json
  artifacts/
```

This is intentionally behind `JobStore` so Phase 2/3 can replace it with PostgreSQL and S3-compatible storage without changing the result schema.

## Verification

Automated tests cover:

- Health and frontend serving
- Spoofed/unsupported upload rejection
- Multicolour image candidate generation
- Transparent PNG handling
- Vector PDF classification and extraction
- Raster PDF classification
- Artifact download
- Invalid PDF page failure diagnostics

Generated fixtures are plumbing tests only. Real-world accuracy remains unmeasured until Phase 2 is evaluated on held-out real seating plans.
