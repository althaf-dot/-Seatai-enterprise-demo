# SeatAI Enterprise — Phase 2 Detector and OCR Plan

## 1. Phase 2 objective

Phase 2 adds learned seat-symbol detection and OCR to the Phase 1 backend.

At the end of Phase 2, for a supported plan the system should produce:

- Detected individual seat symbols with source geometry and calibrated confidence
- Seat type where visible: ordinary, accessible or restricted
- Seat-block detections where individual seats are not drawn or not separable
- OCR text items with polygons, transcription, role candidates and confidence
- Seat-label associations where evidence is sufficient
- Unknown labels where evidence is insufficient
- Diagnostics showing detector, OCR, tiling, fusion and failure reasons
- Benchmark results on held-out real plans, reported by layout and input slice

Phase 2 does **not** complete row/section geometry reconstruction, aisle/VIP/stage semantics, approval workflow or booking integration. Those remain Phase 3–5 work. Region annotations are collected now to avoid relabelling later.

## 2. Recommended default decisions

Unless Althaf chooses otherwise, Phase 2 should proceed with:

1. **Apache-2.0-first licensing.** Avoid Ultralytics YOLO for a closed commercial product unless an Enterprise Licence is purchased or the whole project is open-sourced under AGPL-3.0.
2. **Detector benchmark:** PP-YOLOE+ as primary candidate, RF-DETR Small/Medium as challenger, YOLOX as fallback.
3. **OCR:** PP-OCRv6 small and medium benchmarked through ONNX Runtime; pin exact model files and hashes.
4. **Tiled inference** at native resolution for dense plans. Do not downscale a stadium plan to one 640×640 image.
5. **Evidence fusion:** learned detector + Phase 1 classical candidates + PDF vector/text evidence. No single source silently overrides the others.
6. **Unknown over invented:** missing or low-confidence labels remain `null` with `label_status: "unknown"`.
7. **Dataset before model claims:** no accuracy claim until the locked real-plan test set exists.

## 3. Model options and licensing

Licences must be rechecked for the exact code, checkpoint and deployment package before release. This plan is not legal advice.

| Option | Role in Phase 2 | Licence position | Main advantage | Main risk |
|---|---|---|---|---|
| PP-YOLOE+ S/M/L | Primary detector candidate | PaddleDetection is Apache-2.0 | Dense grid detection suits many small repeated symbols; ONNX export path exists | Paddle training/export toolchain must be pinned and tested |
| RF-DETR Small/Medium | Challenger detector | Nano–Large detection are Apache-2.0; larger/plus sizes use a different licence | Strong modern detector; segmentation variants exist | Query count and dense tiny-object behaviour must be proven on seat tiles |
| YOLOX-M/L | Fallback detector | Apache-2.0 | Mature ONNX/TensorRT/OpenVINO deployment story | Older architecture; may need more tuning for tiny symbols |
| RT-DETRv2 | Optional challenger | Apache-2.0 repository | End-to-end detector, sliced inference support | More integration work; dense-seat query behaviour needs testing |
| Ultralytics YOLO | Only with explicit licence decision | AGPL-3.0 or paid Enterprise Licence for closed commercial/SaaS use | Excellent tooling and OBB support | Licence cost/obligations; do not adopt by default |
| PP-OCRv6 small/medium | Primary OCR candidate | PaddleOCR repository is Apache-2.0; verify exact weights | Multilingual unified model, ONNX deployment, small/medium tiers | Tiny seat numbers still need crop-level testing and possible fine-tuning |

Sources checked for this plan:

- PaddleDetection repository licence: https://github.com/PaddlePaddle/PaddleDetection
- YOLOX repository and deployment: https://github.com/Megvii-BaseDetection/YOLOX
- RF-DETR licence scope: https://rfdetr.roboflow.com/latest/faq/
- Ultralytics licensing: https://www.ultralytics.com/license
- PaddleOCR repository and PP-OCRv6: https://github.com/PaddlePaddle/PaddleOCR
- RT-DETR repository: https://github.com/lyuwenyu/RT-DETR

## 4. Detector design

### 4.1 Classes

Train the first detector with a small, stable class set:

- `seat`
- `accessible_seat`
- `restricted_seat`
- `seat_block`
- `legend_symbol` as an explicit hard-negative class, or ignore-region masking if annotation shows this works better

Do not train stage/field/aisle/VIP as seat-detector classes in Phase 2. Those are region/segmentation tasks for Phase 3, although annotations are collected now.

### 4.2 Geometry

Each detection must include:

- Axis-aligned bounding box for compatibility
- Centre
- Polygon or oriented box where the model/annotation supports it
- Orientation angle estimate or `null`
- Class probabilities or top class plus score
- Tile ID and transform back to source coordinates

If the selected detector predicts only axis-aligned boxes, orientation is estimated later from symbol contour, row tangent and focal geometry. The result must label orientation as inferred, not detected.

### 4.3 Tiling

Dense seating plans require sliced inference:

- Tile sizes to benchmark: 1024×1024 and 1280×1280 source pixels
- Overlap: 20–25%
- Preserve native resolution; choose render DPI so typical seat symbols are approximately 16–64 px where possible
- Run detector per tile, map boxes to source coordinates, then merge duplicates across tiles
- Merge using IoU/centre-distance rules tuned on validation data; benchmark NMS versus weighted box fusion
- Record tile count, tile size, overlap, runtime and merged-duplicate count in diagnostics

Whole-page inference may run in parallel for large blocks/regions, but must not replace tiled seat detection.

### 4.4 Training augmentation

Use augmentations that reflect real plan variation:

- Scale and multi-scale training
- Rotation, including 90°/180°/270° and small-angle rotation
- Colour palette changes, grayscale conversion, inversion where realistic
- Contrast, blur, noise, JPEG/WebP compression
- Line-thickness and symbol-style variation through synthetic data
- Random crop/tiling consistent with inference
- Copy-paste of seat symbols only where background and label consistency are preserved

Avoid augmentations that create impossible label associations or teach the model that legend symbols are seats.

### 4.5 Hard negatives

Training and validation must include:

- Legends and keys
- Logos and icons
- Tables and title blocks
- Architectural symbols
- Text glyphs and numbers
- Section outlines and walls
- Stage/field markings
- Seat-like shapes in advertisements or venue diagrams

False positives in legends are a named failure category in evaluation.

## 5. OCR design

### 5.1 OCR passes

Run OCR at three levels:

1. **Whole-page OCR** for section names, row labels, stage/field labels, legends and titles.
2. **Tiled OCR** for dense plans, with overlap and duplicate merging in source coordinates.
3. **Seat-crop OCR** for numbers inside or immediately beside detected seat symbols.

Seat crops should be batched. Crop expansion, upscaling and contrast variants must be benchmarked; excessive preprocessing can harm tiny text.

### 5.2 Embedded PDF text

For vector/hybrid PDFs:

- Embedded characters/words are evidence, not automatic truth.
- Match embedded text to OCR text by polygon overlap and transcription similarity.
- Prefer embedded text where geometry and transcription agree.
- Report conflicts in diagnostics.
- Use embedded text to supervise association evaluation, not to leak test labels into training.

### 5.3 Text roles

Classify each text item into a role candidate:

- `seat_label`
- `row_label`
- `section_label`
- `stage_field_label`
- `legend_text`
- `title_text`
- `other`
- `unknown`

Role classification combines OCR text pattern, size, position, nearby detector/region evidence and embedded-PDF context. A number alone is not proof that it is a seat label.

### 5.4 Seat-label association

Association is a global assignment problem, not greedy nearest-neighbour matching.

Candidate edges between text items and seats are scored by:

- Text polygon containment inside seat polygon
- Distance from text centre to seat centre, normalised by seat size/pitch
- Relative position consistency within the local seat group
- OCR confidence
- Label pattern plausibility
- Duplicate-label penalty
- Row/section sequence consistency where available

Solve with Hungarian assignment or min-cost matching. Keep alternatives and association score. If the best association is below threshold or ambiguous, leave the seat label unknown and queue it for review.

## 6. Evidence fusion

Phase 2 result generation fuses:

1. Learned detector boxes
2. Phase 1 classical candidates
3. PDF vector objects
4. Embedded PDF text
5. OCR text
6. Representation-level classification

Fusion rules to implement and benchmark:

- Detector detection supported by classical/vector evidence receives higher calibrated confidence.
- Classical-only candidates are retained as `needs_review` only if they pass a strict validation-tuned rule; otherwise they remain diagnostics.
- Vector-only seat symbols in a vector PDF may become detections if repeated-size/shape evidence is strong.
- Detector detections inside legend/title/ignore regions are suppressed or flagged, not exported as seats.
- Seat-block detections prevent invented individual seats inside the block.
- Duplicate detections are merged with provenance listing every supporting source.

Confidence must be calibrated on validation data. Raw detector score, OCR score and association score are stored separately from calibrated probabilities.

## 7. Result schema changes

Phase 2 should introduce `schema_version: "2.0"` while keeping Phase 1 fields available during migration.

New top-level sections:

```json
{
  "schema_version": "2.0",
  "pipeline_version": "phase2-1.0.0",
  "models": {
    "detector": {"name": "pp-yoloe-plus-m", "version": "...", "weights_sha256": "..."},
    "ocr": {"name": "pp-ocrv6-small", "version": "...", "weights_sha256": "..."}
  },
  "detections": {
    "seats": [],
    "seat_blocks": [],
    "suppressed": []
  },
  "text_items": [],
  "associations": [],
  "review_queue": [],
  "diagnostics": {}
}
```

Each seat detection includes:

```json
{
  "detection_id": "seat_det_000001",
  "class": "seat",
  "bbox": {"x": 100, "y": 200, "width": 24, "height": 22},
  "polygon": [[100, 200], [124, 200], [124, 222], [100, 222]],
  "centre": [112, 211],
  "orientation_deg": null,
  "orientation_status": "unknown",
  "detector_score": 0.97,
  "calibrated_confidence": 0.95,
  "supporting_evidence": ["detector", "classical_candidate", "pdf_vector"],
  "label": {
    "value": "A1",
    "status": "detected",
    "ocr_confidence": 0.93,
    "association_score": 0.96,
    "text_item_id": "text_000001"
  },
  "review_status": "accepted|needs_review|suppressed",
  "review_reasons": []
}
```

Unknown labels use:

```json
{"value": null, "status": "unknown", "ocr_confidence": null, "association_score": null, "text_item_id": null}
```

## 8. Backend implementation backlog

### Epic A — Dataset tooling

- Canonical annotation schema and validator
- Dataset registry with provenance, rights, tags and split groups
- COCO export for detector training/evaluation
- OCR crop export
- Dataset freeze/version manifest with hashes
- Annotation agreement reports

### Epic B — Detector training

- Training environment with pinned dependencies
- PP-YOLOE+ training config
- RF-DETR challenger config
- YOLOX fallback config if benchmark requires it
- Synthetic-data generator v1
- Experiment tracking: dataset version, config, seed, weights hash, metrics
- ONNX export and parity test against training-framework inference

### Epic C — Detector inference service

- Model registry and weights-hash verification
- Tiled inference and duplicate merging
- CPU and GPU execution-provider selection
- Batching, timeout and memory limits
- Detector diagnostics and overlay artifacts

### Epic D — OCR service

- PP-OCRv6 small/medium ONNX integration
- Whole-page, tiled and seat-crop OCR
- Text duplicate merging
- Embedded-text reconciliation
- Text-role classification
- OCR diagnostics and overlay artifacts

### Epic E — Association and fusion

- Text-to-seat candidate graph
- Hungarian/min-cost assignment
- Detector/classical/vector fusion
- Legend/ignore-region suppression
- Confidence calibration
- Review-queue generation

### Epic F — API and frontend

- Schema v2 result
- Job stages for detector, OCR, association and fusion
- Frontend summary: detected seats, blocks, OCR items, unknown labels, review count
- Overlay artifact links for detector and OCR
- Clear wording that Phase 2 detections still require review before booking use

### Epic G — Evaluation

- Locked-test evaluation runner
- Per-slice metrics and bootstrap confidence intervals by plan
- Failure taxonomy and example gallery
- Latency/memory benchmark on CPU and GPU
- Model-card and dataset-card generation

## 9. Suggested sequence and effort

Effort assumes one ML engineer plus part-time backend/frontend support and timely access to real plans. Annotation time depends heavily on seat count per plan.

| Workstream | Indicative effort | Dependency |
|---|---:|---|
| Dataset v0 collection, rights and tagging | 1–2 weeks elapsed | Plan supply |
| Annotation guide, tooling and v0 annotation | 2–4 weeks elapsed | Annotators |
| Detector training benchmark | 2–3 engineer-weeks | Dataset v0 |
| OCR integration and crop benchmark | 1–2 engineer-weeks | Sample plans |
| Association/fusion/calibration | 2 engineer-weeks | Detector + OCR outputs |
| Backend/frontend integration | 1–2 engineer-weeks | Schema v2 |
| Pilot dataset v1 and acceptance evaluation | 3–6 weeks elapsed | Annotation capacity |

A credible pilot is therefore approximately **6–10 weeks elapsed** if real plans and annotators are available promptly. Without real plans, only synthetic plumbing and OCR integration can proceed; detector accuracy cannot be established.

## 10. Hardware plan

### Training

- Preferred: NVIDIA GPU with 24–48 GB VRAM for tiled detector training
- Minimum practical: 16 GB VRAM with smaller batch/tile settings
- Store dataset, checkpoints and exports with hashes and retention rules

### Inference

- CPU-only: possible for PP-OCRv6 small and a small detector, but dense tiled plans may be slow
- GPU: L4/T4/A10-class or better for production latency
- Benchmark must report seconds per megapixel, seconds per 1,000 seats, peak memory and tile count

## 11. Decisions required from Althaf

Default recommendations are in Section 2. Decisions that materially affect Phase 2:

1. **Licensing:** confirm Apache-2.0-first, or approve Ultralytics Enterprise Licence exploration.
2. **Data supply:** who provides real plans, how many, and with what training rights?
3. **Priority layouts:** which venue types matter first commercially?
4. **Languages/scripts:** which label languages must OCR support at launch?
5. **Deployment:** CPU-only, GPU server, or both?
6. **Annotation:** internal annotators, external vendor, or Muse-assisted pre-annotation with human review?
7. **Customer-data policy:** may reviewed customer layouts be used for active learning, and under what consent?

## 12. Phase 2 exit criteria

Phase 2 is complete only when:

- Dataset v1 and locked test set are frozen and documented.
- Selected detector and OCR models are pinned with weights hashes and licences recorded.
- Schema v2 results are produced through the backend job API.
- Frontend displays Phase 2 counts, unknown labels, review queue and overlays.
- Benchmark protocol in `PHASE2_BENCHMARK.md` has been run on locked real plans.
- Acceptance gates pass, or failures are explicitly reported with a remediation plan.
- No Phase 2 output is presented as bookable inventory without human review.
