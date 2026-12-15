# SeatAI Enterprise Demo Runbook

## Current status

- Overall product estimate: 55%
- Technical demo workflow: 75%
- Real-plan seat recognition: not yet trained or benchmarked

This demo shows the working platform foundation. It must not be presented as confirmed bookable-seat recognition yet.

## Start the demo

From the project root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
./scripts/run_backend.sh
```

Open:

```text
http://127.0.0.1:8000/
```

Health check:

```bash
curl http://127.0.0.1:8000/api/v1/health
```

## Suggested 5-minute demo flow

1. Show the existing SeatAI editor/workflow.
2. Upload `demo-pack/sample-plans/synthetic_theatre_curved_000043.png`.
3. Show backend health, job progress, raster classification and candidate overlay.
4. Explain candidates are unknown symbols from classical CV, not confirmed seats.
5. Show the synthetic layout preview and state that 350 synthetic plans / 114,078 synthetic seats were generated for training.
6. Show the PP-YOLOE+ training environment and smoke-checkpoint result.
7. Close with the next milestone: first five real plans, annotation validation, Dataset v0, GPU training and held-out accuracy testing.

## Sample-plan Phase 1 results

| Layout | Synthetic seats | Phase 1 classical candidates | Demo note |
|---|---:|---:|---|
| Rectangular | 336 | 26 | Outline symbols are mostly missed |
| Theatre curved | 182 | 223 | Best visual candidate example |
| Circular arena | 556 | 1,055 | Many duplicate/fragment candidates |
| Football stadium | 515 | 328 | Partial candidate coverage |
| F1 grandstand | 212 | 272 | Reasonable visual candidate example |
| Multi-section | 311 | 6 | Dark outline style is mostly missed |
| Irregular arena | 390 | 5,012 | Noise/degradation creates excessive candidates |

These counts demonstrate why classical CV alone is insufficient and why the learned PP-YOLOE+ detector plus real annotated data are required. Do not present candidate counts as seat counts or accuracy.

## Honest closing line

“The upload, analysis, dataset and training foundations are working. The next stage is real-plan annotation and GPU training so we can measure seat, label, row and section accuracy on held-out plans.”
