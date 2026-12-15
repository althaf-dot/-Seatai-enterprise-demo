#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# /tmp can be very small in containerised environments; keep pip unpacking in-workspace.
mkdir -p .tmp .pip-cache ml/vendor
export TMPDIR="$ROOT/.tmp"
export PIP_CACHE_DIR="$ROOT/.pip-cache"

if [ ! -d ml/vendor/PaddleDetection/.git ]; then
  git clone --depth 1 --branch release/2.9 \
    https://github.com/PaddlePaddle/PaddleDetection.git \
    ml/vendor/PaddleDetection
fi

if [ ! -x .venv-training/bin/python ]; then
  python3 -m venv .venv-training
fi

.venv-training/bin/pip install --upgrade pip setuptools wheel
.venv-training/bin/pip install paddlepaddle==3.0.0 \
  -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
.venv-training/bin/pip install \
  -r ml/requirements-training-cpu.txt \
  -r ml/requirements.txt
.venv-training/bin/pip install --no-deps imgaug==0.4.0
.venv-training/bin/pip install 'numpy==1.26.4'

# Materialise the SeatAI config inside the pinned PaddleDetection checkout so
# relative _BASE_ paths resolve exactly as upstream expects.
sed "s#__SEATAI_ROOT__#$ROOT#g" \
  ml/configs/paddledetection/ppyoloe_plus_seatai_m.yml \
  > ml/vendor/PaddleDetection/configs/ppyoloe/ppyoloe_plus_seatai_m.yml

.venv-training/bin/python - <<'PY'
import cv2
import numpy
import paddle
import pycocotools

print(f"paddle={paddle.__version__}")
print(f"cuda_compiled={paddle.is_compiled_with_cuda()}")
print(f"device={paddle.device.get_device()}")
print(f"opencv={cv2.__version__}")
print(f"numpy={numpy.__version__}")
paddle.utils.run_check()
PY

echo "PaddleDetection commit: $(git -C ml/vendor/PaddleDetection rev-parse HEAD)"
echo "SeatAI PP-YOLOE+ config: ml/vendor/PaddleDetection/configs/ppyoloe/ppyoloe_plus_seatai_m.yml"
