# SeatAI all-pattern training run (2026-12-16)

Synthetic-only training/evaluation. This is **not** real-world recognition
accuracy and must not be presented as such. No real validation or locked-test
set exists yet; Althaf's actual Canva/F1/demo plans are still needed.

## PP-YOLOE+ M detector (CPU)

- Continued from the F1-only checkpoint `runs/pp_yoloe_plus_m_f1/0.pdparams`.
- Balanced all-pattern subset: 112 tiles (16 per family: rectangular,
  theatre_curved, circular_arena, football_stadium, f1_grandstand,
  multi_section, irregular_arena), 22,361 annotations.
- 1 epoch, 56 iterations, batch 2, CPU. Loss 2.13 -> ~1.64.
- Checkpoint: `runs/pp_yoloe_plus_m_allpatterns/model_final.pdparams`
  (plus `.pdema`/`.pdopt`). **Not wired into the demo pipeline.**
- Config: `ml/configs/paddledetection/ppyoloe_plus_seatai_allpatterns.yml`.

Held-out synthetic tiles (56 tiles from 14 newly generated plans, seed 90000,
2 per family, 12,401 annotations), same tiles for both checkpoints:

| Checkpoint | AP@[.50:.95] | AP@.50 | AR@100 |
|---|---:|---:|---:|
| F1-only (baseline) | 0.094 | 0.122 | 0.257 |
| All-pattern (new) | 0.119 | 0.143 | 0.280 |

All-pattern training improved held-out synthetic AP, but absolute AP is still
low after one CPU epoch. GPU training, more epochs, and real annotated plans
are required before any production detector claim or demo wiring.

## Classical pipeline held-out evaluation

35 newly generated synthetic plans (seed 90000, 5 per family), centre matching
within 18px:

| Layout | GT | Pred | Precision | Recall |
|---|---:|---:|---:|---:|
| rectangular | 1516 | 1501 | 1.000 | 0.990 |
| theatre_curved | 1431 | 1318 | 0.999 | 0.920 |
| circular_arena | 2319 | 2260 | 0.997 | 0.972 |
| football_stadium | 2645 | 2385 | 0.946 | 0.853 |
| f1_grandstand | 931 | 807 | 0.938 | 0.813 |
| multi_section | 1608 | 1318 | 0.951 | 0.780 |
| irregular_arena | 1899 | 1765 | 0.984 | 0.915 |
| **Total** | **12349** | **11354** | **0.976** | **0.897** |

Shape plans (generated triangle/square/oval): exact counts, P=R=1.000 each
(triangle 130, square 140, oval 108; oval read as circular rings).

No classical threshold change was made: precision is already high and the
recall gaps (multi_section, f1_grandstand, football_stadium) need real-plan
tuning/detector fusion, not a blind threshold relaxation that could re-admit
heading letters as seats.

## Next steps

1. Real annotated plans with rights (Dataset v0), locked real test set.
2. GPU training for many epochs on all patterns; then inference wiring +
   fusion with the classical pipeline and review queue.
3. Tune on Althaf's actual Canva/F1 plan when supplied.
