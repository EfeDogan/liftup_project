#!/usr/bin/env bash
set -euo pipefail

runtime_dir=/workspace/runtime
venv_dir="$runtime_dir/yolo-venv"
model_dir="$runtime_dir/yolo-ilk-deneme"
venv_python="$venv_dir/bin/python"

if [ ! -x "$venv_python" ]; then
    python3 -m venv --system-site-packages "$venv_dir"
fi

"$venv_python" -m pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cu128 \
    'torch==2.11.0+cu128' 'torchvision==0.26.0+cu128'
"$venv_python" -m pip install --no-cache-dir \
    'ultralytics==8.4.220' 'lap==0.5.14' 'numpy==1.26.4' \
    'opencv-python==4.11.0.86' 'pymavlink==2.4.50'

mkdir -p "$model_dir"
cd "$model_dir"
"$venv_python" - <<'PY'
from pathlib import Path

import torch
from ultralytics import YOLO

if not torch.cuda.is_available():
    raise SystemExit("CUDA görünmüyor. NVIDIA Compose ayarını ve nvidia-smi çıktısını kontrol edin.")

print(f"YOLO aygıtı: {torch.cuda.get_device_name(0)}")
YOLO(Path.cwd() / "yolov8m.pt")
print("YOLO ortamı ve yolov8m.pt hazır.")
PY
