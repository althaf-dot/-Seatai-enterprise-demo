# SeatAI PP-YOLOE+ Training Environment

## Status on 14 December 2026

- 350 synthetic plans generated with seed 42.
- 114,078 individual synthetic seats.
- 50 plans per layout family: rectangular, theatre curved, circular arena, football stadium, F1 grandstand, multi-section and irregular arena.
- 324 individual-seat plans and 26 F1 block-only plans.
- 88,222 synthetic text annotations.
- All 350 canonical annotations passed Dataset v0 validation.
- Prepared whole-page COCO data: 350 train plans.
- Tiled COCO data: 1,400 train tiles and 276,388 tile annotations at 1024×1024 with 22% overlap.
- PP-YOLOE+ M CPU smoke training passed for 8 iterations and saved a checkpoint.

Synthetic data is training/augmentation only. There is still no real validation or locked-test set, so no recognition accuracy is claimed.

## Pinned environment

- Python 3.12.3
- PaddlePaddle CPU 3.0.0
- PaddleDetection `release/2.9`
- PaddleDetection commit `b25522a0f4bde8c80603f3ba5e3472059972e3b5`
- NumPy 1.26.4
- OpenCV headless 4.10.0.84
- pycocotools 2.0.8
- imgaug 0.4.0, installed with `--no-deps`
- scikit-image 0.24.0

Exact installed packages are recorded in `ml/requirements-training-lock.txt`.

PaddleDetection is Apache-2.0. Do not substitute the separate PaddleYOLO repository under the default policy; it is GPL-3.0.

## Reproduce setup

```bash
./scripts/setup_pp_yoloe_cpu.sh
```

The script:

1. Clones PaddleDetection `release/2.9` into `ml/vendor/PaddleDetection`.
2. Creates `.venv-training`.
3. Installs PaddlePaddle CPU 3.0.0 from the official CPU package index.
4. Installs `ml/requirements-training-cpu.txt` and `ml/requirements.txt`.
5. Installs imgaug with `--no-deps` because its metadata requires non-headless OpenCV.
6. Materialises the SeatAI config into the PaddleDetection checkout.
7. Runs PaddlePaddle's CPU verification.

Generated data, vendor checkout, virtual environments and runs are Git-ignored.

## Generate and prepare data

```bash
PYTHONPATH=ml .venv/bin/python -m seatai_synthetic \
  --output synthetic-v0 --count 350 --seed 42

PYTHONPATH=ml .venv/bin/python -m seatai_training prepare \
  --synthetic-root synthetic-v0 \
  --output training-data/prepared \
  --synthetic-cap-ratio 0.5

PYTHONPATH=ml .venv/bin/python -m seatai_training tile \
  --prepared-dir training-data/prepared \
  --output training-data/tiles \
  --tile-size 1024 --overlap 0.22 --min-visibility 0.55
```

When real Dataset v0 plans exist, add `--real-root dataset`. Synthetic plans will then be capped and real validation/locked-test plans will remain synthetic-free.

## SeatAI config

Template:

```text
ml/configs/paddledetection/ppyoloe_plus_seatai_m.yml
```

Materialised config:

```text
ml/vendor/PaddleDetection/configs/ppyoloe/ppyoloe_plus_seatai_m.yml
```

Detector classes:

1. `seat`
2. `accessible_seat`
3. `restricted_seat`
4. `seat_block`
5. `legend_symbol`

The tiled COCO `file_name` already contains `images/train/...`, so `image_dir` is `.` in the SeatAI config. Setting it to `images/train` duplicates the path.

## CPU smoke training

The verified smoke run used eight synthetic tiles, batch size 1, one epoch, no pretrained weights and CPU only:

```bash
cd ml/vendor/PaddleDetection
../../../.venv-training/bin/python tools/train.py \
  -c configs/ppyoloe/ppyoloe_plus_seatai_m.yml \
  -o epoch=1 log_iter=1 worker_num=0 \
     TrainReader.batch_size=1 \
     TrainDataset.anno_path=coco_tiles_smoke_train.json \
     EvalDataset.anno_path=coco_tiles_smoke_train.json \
     save_dir=$HOME/workspace/seatai-enterprise/runs/pp_yoloe_plus_m_smoke \
     pretrain_weights= use_gpu=false
```

Observed throughput was roughly 0.07–0.16 images/second for PP-YOLOE+ M at 512–768px on this CPU environment. A full 1,400-tile synthetic epoch would therefore take hours on CPU. Use a GPU for real pretraining/fine-tuning, increase batch size, and scale learning rate according to PaddleDetection guidance.

## Full training command shape

After real validation data and GPU setup exist:

```bash
cd ml/vendor/PaddleDetection
../../../.venv-training/bin/python tools/train.py \
  -c configs/ppyoloe/ppyoloe_plus_seatai_m.yml \
  --eval \
  -o epoch=80 \
     TrainReader.batch_size=8 \
     TrainDataset.anno_path=coco_tiles_train.json \
     EvalDataset.anno_path=coco_tiles_validation.json \
     save_dir=$HOME/workspace/seatai-enterprise/runs/pp_yoloe_plus_m_v0 \
     use_gpu=true
```

Before a full run:

- Replace synthetic smoke evaluation with real validation tiles.
- Confirm pretrained-weight licence and hash.
- Record dataset manifest hash and synthetic proportion.
- Tune learning rate for total batch size.
- Benchmark 1024 vs 1280 tiles on real validation data.
- Keep locked-test data untouched until final acceptance evaluation.
