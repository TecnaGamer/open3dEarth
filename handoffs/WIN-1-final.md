# WIN-1 final: isolated CUDA PyTorch env on the Windows LAN PC

Status: DONE. Everything lives in C:\open3d on the Windows LAN PC. (LOCAL-MEASURED unless noted.)

## Preconditions checked
- Busy signals (BeamNG* process, python run_series/pgate/tq*, gpu-hold file): none present before each step.
- GPU: NVIDIA GeForce RTX 3060, 12288 MiB, 67 MiB used at start, driver 610.88. C: free 30.9 GB.

## Commands (ssh with the project default key; PowerShell scripts piped on stdin, run at BelowNormal)
- Check/connect: `ssh -q -o BatchMode=yes <user>@<win-ip> powershell -NoProfile -Command - < script.ps1`
- uv: downloaded from `https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip` (+ `.sha256`) into C:\open3d\dl, expanded to C:\open3d\uv. uv 0.13.13.
  - sha256 published and actual both `b656d0fee47bfac6d2656743c74131b248aaadcfa7359fa0b0c05b07d8ed576a` (match).
- Env vars set per-process only (no system change): UV_CACHE_DIR=C:\open3d\uvcache, UV_PYTHON_INSTALL_DIR=C:\open3d\pythons.
- `uv venv C:\open3d\venv --python 3.12 --managed-python` -> CPython 3.12.16 (uv-managed, inside C:\open3d). A first attempt picked up a pre-existing user Python; that venv was deleted and recreated with --managed-python so nothing outside C:\open3d is referenced.
- `uv pip install --python venv\Scripts\python.exe --index-url https://download.pytorch.org/whl/cu130 torch==2.14.1+cu130 torchvision==0.29.1+cu130`
- Other packages from PyPI: transformers==5.27.0, safetensors==0.8.0, pillow==13.0.0, numpy==2.5.5 (plus deps, e.g. huggingface-hub 2.6.0, tokenizers 0.23.3).

## Problem found
Using cu126 index with an extra PyPI index silently resolved torch 2.15.0 CPU from PyPI (torch.cuda.is_available False). Fix: install torch/torchvision from the CUDA index only with an exact `+cu130` pin. cu130 chosen because the driver (610.x) supports CUDA 13; cu126 index tops out at torch 2.14.1, cu132 has 2.15.0 (not chosen, newer than needed).

## Smoke test (C:\open3d\smoke.py, run with `python -I`, BelowNormal, memory fraction 10/12, busy re-check every 5 s)
job note C:\open3d\job.txt written before and deleted after. Read back from C:\open3d\smoke.txt:
- torch 2.14.1+cu130, cuda_avail True, device NVIDIA GeForce RTX 3060
- 8050 matmuls 4096x4096 fp16 in 45.2 s = 24.48 TFLOPS, not aborted by busy signal
- peak allocated 136 MiB, reserved 148 MiB; outputs finite

## Size / cleanup
- Total C:\open3d 6.66 GB right after install; 3.16 GB after deleting the uv cache and download dir (limit 8 GB). C: free about 30 GB after cleanup.
- No python processes left running; job.txt removed. No PATH/registry/system changes.
- Files remaining: uv, pythons, venv, smoke.py, smoke.txt.
