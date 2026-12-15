# SeatAI Dataset v0 Tooling

Dataset v0 tooling is implemented in `ml/seatai_dataset`. It manages real seating-plan intake, canonical annotations, validation, group-aware splits, coverage statistics, frozen manifests and derived training exports.

It does not train a model and does not create ground truth automatically. Phase 1 pre-annotations are drafts for human correction.

## Install

From the project root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
.venv/bin/pip install -r ml/requirements.txt
```

Run commands with:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset --help
```

## Initialise a dataset

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset init --root dataset
```

This creates:

```text
dataset/
  registry.jsonl
  sources/
  annotations/
  exports/
  manifests/
```

Real customer plans and annotations should not be committed unless rights and repository policy explicitly allow it. The project `.gitignore` excludes dataset sources, annotations, exports and manifests by default.

## Register a real plan

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset register \
  --root dataset \
  --file /path/to/theatre-plan.pdf \
  --rights licensed_for_training \
  --provenance "Venue licence agreement reference" \
  --layout theatre,curved,multi_section \
  --input-type vector_text_pdf \
  --representation individual_seats \
  --languages en \
  --venue-group venue_example \
  --template-group template_example \
  --page 1
```

Registration:

- Verifies PDF/PNG/JPG/WebP magic bytes
- Hashes the source with SHA-256
- Rejects duplicate source/page registrations
- Copies the source into `dataset/sources/<plan_id>/`
- Creates a draft canonical annotation in `dataset/annotations/<plan_id>.json`
- Records rights, provenance, tags and venue/template groups in `registry.jsonl`

Rights values:

- `owned`
- `licensed_for_training`
- `customer_consented`
- `evaluation_only`
- `unknown`

Train-split annotations require owned, licensed or customer-consented rights.

## Validate annotations

One annotation:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset validate \
  --annotation dataset/annotations/plan_example.json
```

Whole dataset:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset validate --root dataset
```

Validation includes JSON Schema checks plus semantic checks:

- Duplicate seat/region/text IDs
- Polygons outside source bounds or with zero area
- Legible labels without transcription
- Illegible/unknown labels with guessed values
- Broken text-to-seat links
- Individual seats invented inside block/zone-only plans
- Draft annotations assigned to train/validation/locked-test
- Training rights enforcement

## Coverage statistics

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset stats --root dataset
```

Reports plan/seat/text counts, layout/input/representation/split/rights coverage, label status, validation totals and progress against Dataset v0 targets.

## Group-aware splits

Preview only:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset split \
  --root dataset --seed 42 --validation-ratio 0.15 --locked-test-ratio 0.20
```

Write assignments:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset split \
  --root dataset --seed 42 --validation-ratio 0.15 --locked-test-ratio 0.20 --write
```

Plans sharing a template group, or venue group if no template group exists, are assigned to the same split. Existing locked-test plans are protected unless `--force-locked-test` is explicitly supplied.

## Freeze a dataset version

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset freeze \
  --root dataset --version dataset-v0.1
```

Freezing fails if validation errors exist. The manifest records source hashes, annotation hashes, splits, groups, counts, rights and coverage statistics.

## Derived exports

Exports require reviewed annotations; draft annotations are rejected.

COCO:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset export-coco \
  --root dataset --split train --output dataset/exports/coco-train.json
```

YOLO-derived axis-aligned labels:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset export-yolo \
  --root dataset --split train --output-dir dataset/exports/yolo-train
```

OCR manifest and raster crops:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset export-ocr \
  --root dataset --split train \
  --output dataset/exports/ocr-train.jsonl \
  --crop-dir dataset/exports/ocr-crops
```

Canonical polygon JSON remains the source of truth. COCO/YOLO/OCR files are derived exports.

## Phase 1 pre-annotation import

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset preannotate-phase1 \
  --result /path/to/phase1-result.json \
  --output dataset/annotations/plan_example.json \
  --plan-id plan_example \
  --rights licensed_for_training \
  --provenance "Venue licence agreement reference" \
  --layout theatre,curved
```

Classical candidates become ambiguous draft seats with unknown labels. Embedded PDF words become unknown-role draft texts. A human must verify class, geometry, labels, rows, sections and regions before the annotation can enter any split.

For block/zone candidate plans, individual candidate seats are not carried into the draft.

## Annotation agreement

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_dataset agreement \
  --left annotations/annotator-a.json \
  --right annotations/annotator-b.json
```

Reports seat/region/text matching, mean IoU, centre error, label agreement and transcription agreement.

## Next step after tooling

Collect and register the first real plans, annotate five plans, review disagreements, freeze annotation guide v1, then complete Dataset v0. Detector training should not begin from draft or synthetic-only annotations.
