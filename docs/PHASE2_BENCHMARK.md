# SeatAI Phase 2 — Benchmark Protocol and Acceptance Gates

## 1. Principles

- Evaluate on real, held-out seating plans.
- Keep the locked test set separate from training and validation.
- Split by venue/source/template group to prevent leakage.
- Report every metric by layout family, input type, representation level and quality slice.
- Report counts and denominators with every percentage.
- Use plan-level bootstrap confidence intervals; seats from one plan are not independent samples.
- Synthetic data may be used for training/augmentation, never as test evidence.
- A model that abstains correctly on illegible input is better than one that invents labels.

## 2. Benchmark sets

### Validation set

Used for:

- Model selection
- Tile size and overlap selection
- NMS/fusion thresholds
- OCR crop settings
- Association thresholds
- Confidence calibration

### Locked test set

Used only for final Phase 2 acceptance reporting.

Minimum pilot target:

- At least 40 real plans
- At least 10,000 individual seat instances where seats are drawn
- Representation from rectangular, theatre, curved/circular, multi-section, stadium, F1 grandstand and irregular arena layouts
- Vector PDF, hybrid/scanned PDF and raster-image slices
- Block-only plans included as a separate slice

If a slice has too few plans, report it as exploratory rather than claiming acceptance.

## 3. Seat-detection metrics

Match predicted seats to ground-truth seats using both:

1. Centre distance within an agreed fraction of local seat pitch, initially 0.5 × pitch.
2. Polygon/box IoU, initially IoU ≥ 0.5.

Report:

- Precision
- Recall
- F1
- Seat-count error per plan: `abs(predicted - actual) / actual`
- Duplicate rate
- False positives in legend/title/ignore regions
- Missed-seat rate by seat size in pixels
- Centre error in pixels and as a fraction of seat pitch
- Class accuracy for accessible/restricted seats where annotated
- Seat-block detection precision/recall and polygon IoU
- Invented individual seats inside block-only regions

## 4. OCR and association metrics

Report separately for embedded text, whole-page OCR, tiled OCR and seat-crop OCR:

- Text-detection precision/recall/F1
- Transcription exact-match accuracy
- Character error rate
- Seat-label exact-match accuracy on legible labels
- Unknown-label rate
- Incorrect-label rate
- Association accuracy: correct text linked to correct seat
- Duplicate-label rate
- Row-label and section-label transcription accuracy
- Text-role classification accuracy

Unknown labels are not counted as correct transcriptions. Report coverage and accuracy together so a model cannot look accurate by labelling only easy seats.

## 5. Confidence and review metrics

- Calibration error for detector confidence
- Calibration error for label/association confidence
- Review-queue precision: proportion of queued items that truly need correction
- Review-queue recall: proportion of errors captured by the queue
- Accepted-without-review error rate
- Estimated manual corrections per 1,000 seats
- Review time per plan and per 1,000 seats in a timed human study

## 6. Performance metrics

Report on named hardware:

- End-to-end job latency per plan
- Detector latency, OCR latency, association/fusion latency
- Seconds per megapixel
- Seconds per 1,000 detected seats
- Tile count and tile size
- Peak CPU RAM and GPU VRAM
- Failure/timeout rate
- CPU-only and GPU results separately

## 7. Initial acceptance gates

These gates apply to the locked test set. They should be confirmed after Dataset v0 reveals the actual difficulty distribution, but must not be lowered retrospectively to make a failing model pass.

### Vector/text PDFs with individual seat symbols

- Seat precision ≥ 98%
- Seat recall ≥ 98%
- Median seat-count error ≤ 1%
- Legible seat-label association accuracy ≥ 98%
- Legend/title false positives ≤ 0.5% of predicted seats

### Clean raster images with individual seat symbols

- Seat precision ≥ 95%
- Seat recall ≥ 95%
- Median seat-count error ≤ 2%
- Legible seat-label exact-match accuracy ≥ 95%
- Association accuracy ≥ 95%

### Complex stadium, grandstand and irregular arena plans

- Where individual seats are drawn: seat precision and recall ≥ 92%
- Where blocks are drawn: seat-block recall ≥ 95% and median polygon IoU ≥ 0.85
- Invented individual seats inside block-only regions: **zero tolerance** for accepted output; any such detections must be suppressed or sent to review
- Section/row labels that are legible: transcription accuracy ≥ 93%

### Uncertainty behaviour

- 100% of missing/illegible labels remain unknown rather than invented.
- Low-resolution or blurred inputs produce low-confidence/partial results or a clear failure.
- Duplicate labels and overlapping detections are always flagged.
- Accepted-without-review seat error rate ≤ 1% on clean inputs and ≤ 3% on complex inputs.
- Confidence calibration error ≤ 0.05 on validation and locked test reporting.

### Performance

- Ordinary theatre plan completes within 30 seconds on production hardware.
- Dense stadium plan runs asynchronously with progress and no browser freeze.
- Job failure rate below 1% on supported inputs, excluding intentionally corrupt files.

## 8. Failure taxonomy

Every benchmark run must classify failures into:

- Missed tiny seat
- Merged adjacent seats
- Split seat symbol
- Legend/icon false positive
- Text glyph false positive
- Architectural-detail false positive
- Duplicate across tiles
- Wrong seat type
- OCR character substitution
- OCR missed text
- Wrong text role
- Wrong seat-label association
- Duplicate label
- Block mistaken for individual seats
- Individual seats invented inside a block
- Low-resolution/illegible input not abstained
- Runtime/memory failure

Each category needs example overlays and counts by slice.

## 9. Model-selection rule

Select the detector/OCR combination using locked validation criteria, in this order:

1. Seat F1 and count error on real validation plans
2. Worst-slice recall, especially tiny seats and complex layouts
3. Legend false-positive rate
4. Label association accuracy
5. Calibration and review-queue quality
6. Latency and memory on target hardware
7. Licence and operational complexity

COCO mAP or vendor OCR benchmark scores must not decide the model. Seat symbols and tiny labels are a different distribution.

## 10. Required benchmark report

Each release candidate must publish:

- Dataset version and split manifest hash
- Annotation guide version
- Model names, versions, weights hashes and licences
- Training config and synthetic-data proportion
- Validation and locked-test metrics by slice
- Confidence intervals and denominators
- Latency/hardware results
- Failure taxonomy with examples
- Known limitations and unsupported inputs
- Rollback model version
