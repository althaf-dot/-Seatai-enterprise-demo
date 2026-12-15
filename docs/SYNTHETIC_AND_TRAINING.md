# SeatAI Synthetic Generator and Training Scaffold

This increment adds:

- `ml/seatai_synthetic` — deterministic synthetic seating-plan generator
- `ml/seatai_training` — data preparation, tiling, experiment registry, training-plan adapters and prediction evaluation
- `ml/configs/*.yaml` — approved Apache-2.0-first detector/OCR experiment configs

Synthetic data is for pretraining, augmentation and pipeline smoke tests only. It must never be used as validation or locked-test evidence, and synthetic-only results must not be reported as recognition accuracy.

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-dev.txt
.venv/bin/pip install -r ml/requirements.txt
```

Heavy training frameworks are intentionally not installed by default. PaddlePaddle/PaddleDetection, RF-DETR/PyTorch, YOLOX and PaddleOCR should be pinned in a separate training environment after Dataset v0 exists.

## Generate synthetic plans

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_synthetic \
  --output synthetic-v0 \
  --count 350 \
  --seed 42
```

Optional layout subset:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_synthetic \
  --output synthetic-theatre \
  --count 100 \
  --seed 1000 \
  --layouts rectangular,theatre_curved,multi_section
```

Generated layout families:

- `rectangular`
- `theatre_curved`
- `circular_arena`
- `football_stadium`
- `f1_grandstand` — individual seats or block-only rows
- `multi_section`
- `irregular_arena`

Each plan includes:

- PNG image
- Canonical annotation JSON compatible with `docs/schemas/annotation.schema.json`
- Seat polygons, orientation, row/section IDs and labels where rendered
- Accessible/restricted seats
- Section, aisle, stage, pitch, track, arena, VIP, legend and title regions where applicable
- Legend symbols as hard negatives
- Text polygons/transcriptions/roles for rendered seat and section labels
- Deterministic seed and style metadata
- `split: train`, `synthetic: true`, training-only warnings in the manifest

Style variation includes palettes, symbol shapes, label placement/absence, line width, blur, noise, JPEG artefacts, low contrast and rotation. Rotated annotations are transformed with the image.

## Prepare training data

Merge reviewed real Dataset v0 annotations with capped synthetic data:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_training prepare \
  --real-root dataset \
  --synthetic-root synthetic-v0 \
  --output training-data/prepared \
  --synthetic-cap-ratio 0.5
```

Rules enforced:

- Synthetic plans are train-only.
- Draft real annotations are excluded.
- Invalid annotations fail preparation.
- Synthetic train plans are capped to the requested fraction when real train plans exist.
- Synthetic-only preparation is allowed for smoke tests but is marked `benchmarkable: false` with warnings.
- PDF sources must be rendered to raster images before detector training preparation.

Outputs:

```text
training-data/prepared/
  images/{train,validation,locked_test}/
  annotations/{train,validation,locked_test}/
  coco_train.json
  coco_validation.json
  coco_locked_test.json
  manifest.jsonl
  summary.json
```

## Tile dense plans

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_training tile \
  --prepared-dir training-data/prepared \
  --output training-data/tiles \
  --tile-size 1024 \
  --overlap 0.22 \
  --min-visibility 0.55
```

Tiles preserve plan ID and tile origin. Seat polygons/bboxes are clipped to tile bounds and kept only when enough of the seat remains visible. Empty tiles are retained as hard negatives. Region polygons remain in whole-page COCO; tiled v1 focuses on seat-symbol detection.

Benchmark both 1024 and 1280 tile sizes once real validation data exists.

## Experiment configs

Provided configs:

- `ml/configs/detector_pp_yoloe_plus_m.yaml`
- `ml/configs/detector_rf_detr_small.yaml`
- `ml/configs/detector_yolox_m.yaml`
- `ml/configs/ocr_pp_ocrv6_small.yaml`
- `ml/configs/ocr_pp_ocrv6_medium.yaml`

Config validation enforces the approved policy:

- Detector families: PP-YOLOE+, RF-DETR, YOLOX or RT-DETR
- RF-DETR limited to Nano/Small/Medium/Large under the default Apache-2.0 policy
- OCR family: PP-OCRv6
- Licence field must record Apache-2.0
- Ultralytics YOLO configs are rejected unless a future explicit AGPL/Enterprise licence decision changes the policy in code and documentation

## Dry-run training plan

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_training plan \
  --config ml/configs/detector_pp_yoloe_plus_m.yaml \
  --run-dir runs/dry-run
```

The plan reports:

- Prepared/tiled data checks
- Whether validation and benchmarkable real data exist
- Missing framework dependencies/checkouts
- Exact external command to review
- `ready_to_train: false` until data and dependencies are present

The scaffold does not pretend training happened. Actual PP-YOLOE+ training runs through a pinned PaddleDetection checkout; RF-DETR/YOLOX/RT-DETR adapters are explicit entry points to implement against pinned framework APIs after Dataset v0 is available.

## Create an experiment record

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_training create-experiment \
  --config ml/configs/detector_pp_yoloe_plus_m.yaml \
  --runs-dir runs
```

Creates a timestamped run directory containing:

- Copied config and config hash
- Data summary and manifest hash where available
- Environment record
- Training plan and dependency checks
- `run.json`
- `MODEL_CARD.md` template

## Evaluate predictions

Prediction format:

```json
[
  {
    "plan_id": "plan_example",
    "class": "seat",
    "bbox": [100, 150, 52, 44],
    "score": 0.93
  }
]
```

Run:

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_training evaluate \
  --annotations-dir training-data/prepared/annotations/locked_test \
  --predictions predictions.json \
  --score-threshold 0.25 \
  --iou-threshold 0.5
```

Reports overall and per-layout precision, recall, F1, legend false positives, centre error, count error and per-plan counts.

## Recommended next sequence

1. Generate 350–700 synthetic plans for pretraining/augmentation.
2. Collect and annotate real Dataset v0 plans.
3. Prepare data with synthetic capped at 30–50% of train plans.
4. Tile at 1024 and 1280; compare on real validation only.
5. Pin PaddlePaddle/PaddleDetection and train PP-YOLOE+ M.
6. Benchmark RF-DETR Small as challenger.
7. Benchmark PP-OCRv6 small vs medium on real text crops.
8. Export ONNX, record hashes, verify runtime parity and latency.
9. Report locked-test metrics only after the locked set is frozen.
