# SeatAI Phase 2 — Dataset and Annotation Plan

## 1. Purpose

Phase 2 cannot be delivered responsibly from model code alone. The detector and OCR association logic need real seating plans with documented rights, consistent annotations and a locked test set.

This plan defines:

- What data to collect
- How much is needed for a pilot and for production
- What to annotate now so Phase 3 does not require relabelling
- How to split, version and audit the dataset
- How synthetic data may and may not be used

## 2. Non-negotiable data rules

1. Every plan must have recorded provenance and training/evaluation rights.
2. Customer plans must not be used for training without explicit contractual permission.
3. Public availability does not imply training rights.
4. The locked test set must never be used for training, threshold tuning or model selection.
5. Splits must be by venue/source/template family, not by random tiles from the same plan.
6. Illegible labels are annotated as `unknown` or `illegible`; annotators must not guess.
7. Block-only plans must not be annotated with invented individual seats.
8. Generated fixtures may test plumbing, but must not be reported as real-world accuracy.

## 3. Dataset stages

### Dataset v0 — pipeline and annotation validation

Purpose: prove annotation, training, tiling, inference, OCR association and evaluation end to end.

- 40–60 real plans
- At least 10,000 individual seat instances where seats are drawn
- Every major layout family represented at least a few times
- At least 10 plans reserved as an initial validation set
- No production accuracy claim from v0

Exit criteria:

- Annotation guide produces consistent labels between two annotators.
- Detector training and ONNX export run reproducibly.
- Evaluation code reports per-plan and per-slice metrics.
- Failure taxonomy is populated with real examples.

### Dataset v1 — pilot model

Purpose: train the first model that can be evaluated against Phase 2 acceptance gates.

- 150–300 real plans
- At least 50,000 individual seat instances where seats are drawn
- At least 40 locked test plans, distributed across layout/input slices
- Multiple venues, export tools, colour palettes, fonts and resolutions
- Hard negatives in every split

### Dataset v2 — production hardening

Purpose: improve coverage and reduce manual-review effort.

- 800–1,500 real plans, expanded through consented customer pilots and active learning
- Long-tail layout styles and languages/scripts
- Repeated benchmark releases with frozen test-set versions
- Drift monitoring by source type and venue family

These are planning targets, not guarantees. Diversity, annotation quality and similarity to customer inputs matter more than raw count.

## 4. Required coverage matrix

Each plan receives tags for layout, input, representation and quality. Quotas should be monitored as a matrix, not only as totals.

### Layout families

- Ordinary rectangular
- Theatre / auditorium
- Tournament / arena with central floor
- Football stadium
- F1 grandstand
- Curved seating
- Circular / radial seating
- Irregular arena
- Multi-section / multi-tier
- Layouts with aisles, VIP areas, stages and central fields

### Input types

- Vector/text PDF
- Hybrid PDF
- Scanned/raster PDF
- PNG
- JPG/JPEG
- WebP
- Screenshot
- Photograph or perspective-distorted image, if this is a supported customer input

### Representation levels

- `individual_seats`: every seat is drawn
- `rows_or_blocks`: rows/blocks are drawn, individual seats are not reliably separable
- `zones_only`: only sections/areas are shown
- `mixed`: different areas use different representation levels

### Visual variation

- Black-and-white plans
- Single-colour seat symbols
- Multicolour category plans
- Dark backgrounds
- Transparent PNG/WebP
- Thin outlines and filled symbols
- Seat numbers inside symbols
- Seat numbers beside symbols
- No seat numbers
- Row labels at one or both ends
- Numeric section names
- Named sections/stands
- Legends containing seat-like symbols
- Logos, title blocks, tables and architectural detail
- Low resolution, blur, JPEG artefacts, shadows and scan noise
- Rotated plans and rotated labels

## 5. Annotation classes

Annotate region classes in Phase 2 even though full geometry reconstruction is Phase 3. This avoids paying to relabel the same plans later.

### Seat-level classes

| Class | Geometry | Notes |
|---|---|---|
| `seat` | Polygon or oriented box | Ordinary individual seat symbol |
| `accessible_seat` | Polygon or oriented box | Wheelchair/accessible symbol or clearly marked space |
| `restricted_seat` | Polygon or oriented box | Individually marked restricted/blocked seat |
| `seat_block` | Polygon | Dense block where individual seats are not drawn or not separable |
| `legend_symbol` | Polygon/box | Hard negative; never exported as a seat |

### Region classes

| Class | Geometry |
|---|---|
| `section_block` | Polygon |
| `aisle_walkway` | Polygon |
| `stage` | Polygon |
| `field_pitch_court` | Polygon |
| `track_circuit` | Polygon |
| `arena_floor` | Polygon |
| `vip_area` | Polygon |
| `restricted_area` | Polygon |
| `entrance_exit` | Polygon/box |
| `obstruction` | Polygon |
| `legend` | Polygon |
| `title_block` | Polygon |
| `ignore_region` | Polygon |

### Text annotations

Each visible text item should have:

- Polygon
- Exact transcription, preserving case and punctuation
- Text role: `seat_label`, `row_label`, `section_label`, `stage_field_label`, `legend_text`, `title_text`, `other`, `unknown`
- Legibility: `legible`, `partially_legible`, `illegible`
- Language/script where known
- Linked seat/row/section ID where the association is unambiguous

Embedded PDF text may pre-fill annotations, but a human must verify role and association on sampled pages.

## 6. Seat annotation rules

For each individual seat, annotate:

- Tight polygon or oriented bounding box around the symbol
- Centre derived from geometry, not manually guessed
- Seat type
- Orientation/facing angle where visible; otherwise `null`
- Seat label transcription or `unknown`/`illegible`
- Row ID and row label where known
- Section ID and section name where known
- Visibility: `clear`, `partially_occluded`, `ambiguous`
- Whether the symbol is in a legend or ignore region

Rules:

- Do not annotate a seat inside a block-only region.
- Do not split a merged symbol unless individual seat boundaries are visible or unambiguously implied by repeated geometry.
- If a symbol could be a seat or a table/icon, mark it ambiguous and send it for adjudication.
- Keep the polygon tight; loose boxes harm small-object training and centre accuracy.
- For rotated seats, use oriented geometry. An axis-aligned box alone is insufficient for final orientation.

## 7. Canonical annotation format

The canonical dataset format is project JSON, defined in `docs/schemas/annotation.schema.json`. Training exports are derived from it:

- COCO detection/segmentation for detector benchmarking
- YOLO-style text labels only as a derived export, never as the source of truth
- OCR crop dataset with transcription and role
- Text-association dataset linking text IDs to seat/row/section IDs

Example: `docs/examples/annotation.example.json`.

Each plan record must include:

- Dataset plan ID
- Source filename/hash
- Rights/provenance record
- Venue/source/template group ID for splitting
- Page number and source dimensions
- Layout/input/representation/quality tags
- Split assignment
- Annotation version and reviewer status

## 8. Annotation workflow

1. **Intake:** verify rights, hash the file, record provenance and tags.
2. **Phase 1 preprocessing:** render/decode, classify PDF type and generate classical candidates.
3. **Pre-annotation:** use vector objects, embedded text and classical candidates to propose boxes/text. Pre-annotations are not ground truth.
4. **Human annotation:** annotator corrects seats, regions, text and hierarchy.
5. **Independent review:** a second reviewer checks a sample, plus all ambiguous plans.
6. **Adjudication:** disagreements update the guide and affected annotations.
7. **Dataset freeze:** version the dataset, splits and annotation guide together.
8. **Export:** generate training/validation/test exports from the frozen canonical JSON.

Quality controls:

- Double-annotate at least 10% of pilot plans.
- Measure seat-instance agreement, centre deviation, label transcription agreement and region IoU.
- Track annotation time per 1,000 seats.
- Maintain a failure/ambiguity log with examples.

## 9. Synthetic data

Synthetic layouts are useful for pretraining and augmentation, especially for:

- Curved, radial and irregular geometry
- Colour palette variation
- Font and label-position variation
- Rotation, blur, compression and resolution degradation
- Rare seat-symbol styles

Rules:

- Generate from parametric vector layouts with known ground truth.
- Keep synthetic data out of validation and locked test sets.
- Cap synthetic proportion in each training run and report it.
- A model improvement must be proven on real held-out plans.
- Do not use synthetic seat counts or labels as customer-facing recognition evidence.

## 10. Active learning

After the pilot model exists:

1. Run inference on newly consented plans.
2. Select plans with low confidence, disagreement between detector/classical/vector evidence, or under-represented tags.
3. Annotate those plans first.
4. Add them to training only after review.
5. Keep a separate locked test set untouched.

Customer corrections may enter training only where the contract permits it and after quality review.

## 11. Immediate data actions

1. Confirm who can supply real plans and under what rights.
2. Collect the first 40–60 plans for Dataset v0.
3. Tag them by layout/input/representation/quality.
4. Select annotation tooling that supports polygons, oriented boxes, text transcription and hierarchy IDs.
5. Annotate five plans, review disagreements, then freeze annotation guide v1.
6. Complete v0 and train the first benchmark models.
