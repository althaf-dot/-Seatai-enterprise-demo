# SeatAI Real Seating Plan Intake

Upload real seating plans in PDF, JPG/JPEG, PNG or WebP. A ZIP is fine for a batch.

## Ideal first batch

Start with 5 plans to validate annotation rules, then expand to Dataset v0 at 40–60 plans.

A useful first five:

1. Clean rectangular or theatre plan with individual seats and labels
2. Curved theatre/arena plan
3. Multi-section stadium or grandstand plan
4. Block/zone-only stadium or F1 grandstand plan
5. Difficult real example: scanned, low contrast, dense, rotated or irregular

Do not send only easy examples. Real failure cases are valuable, provided the seats/labels are still human-identifiable.

## Metadata needed for each plan

Use `docs/real_plan_intake_template.csv`, or simply include the same details in your upload message.

Required:

- Filename
- Rights status: `owned`, `licensed_for_training`, `customer_consented`, `evaluation_only` or `unknown`
- Provenance: where it came from and the licence/consent reference
- Layout families: rectangular, theatre, tournament, football_stadium, f1_grandstand, curved, circular, irregular_arena, multi_section
- Input type: vector_text_pdf, hybrid_pdf, scanned_pdf, png, jpeg or webp
- Representation: individual_seats, rows_or_blocks, zones_only, mixed or unknown
- Venue group: same venue plans must share a group ID
- Template group: same source template/design system must share a group ID
- Page number for multi-page PDFs
- Languages/scripts visible
- Quality notes: clean, scanned, low_contrast, rotated, dense, cropped, etc.

Important: public availability does not automatically grant training rights. If rights are unknown, mark `unknown`; the plan can be inspected for evaluation planning but must not enter training.

## What happens after upload

1. Register each plan with hash, rights and provenance.
2. Run Phase 1 classification/extraction and diagnostics.
3. Create draft pre-annotations where useful.
4. Annotate/review the first five plans.
5. Check annotator agreement and freeze annotation guide v1.
6. Assign group-aware train/validation/locked-test splits.
7. Mix real train data with capped synthetic data.
8. Train/benchmark PP-YOLOE+ and PP-OCRv6 on real validation data.
9. Keep locked-test plans untouched until final acceptance evaluation.

Customer plans will not be used for training without explicit consent recorded in the intake metadata.
