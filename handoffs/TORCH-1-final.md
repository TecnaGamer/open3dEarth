# TORCH-1 final (implementer, environment)

## Result
Isolated env `<data>/envs/torch/venv` (<data>=/home/tecnagamer/open3dearth-data), Python 3.14.10 (venv created by uv from /usr/bin/python3.14 as a read-only interpreter; system Python/other envs untouched; no sudo).
PyTorch 2.15.0+rocm10.0, torchvision 0.29.2+rocm10.0, transformers 5.27.0, safetensors 0.8.0, pillow 13.0.0, numpy 2.5.5, triton-rocm 3.9.0 (+ rocm-sdk-core/libraries 10.0.0, device package gfx1100 only).

## Wheel index choice (PUBLISHED, queried 2026-12-09)
download.pytorch.org/whl/rocm10.1 exists but holds no torch 2.x build for this platform; rocm10.0 is the newest index with cp314 torch (2.15.0). rocm7.14/7.2/7.1 also exist. Wheels bundle their own ROCm user-space (rocm-sdk-* packages; torch.version.hip 7.15), so they do not use /opt/rocm 10.1.0 userland; only the kernel driver. DEDUCED: should work with the installed driver, UNTESTED on GPU. Python 3.14 is supported, so no other Python was needed.

## Commands (all in <data>/envs/torch)
- `uv venv --python /usr/bin/python3.14 venv`
- requirements.in -> `UV_CACHE_DIR=$PWD/uvcache uv pip compile requirements.in --python venv/bin/python --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/rocm10.0 --index-strategy unsafe-best-match --generate-hashes -o requirements.lock`
- The lock pulled device packages for ~25 GPU archs; filtered to gfx1100 only -> requirements.filtered.lock (48 pins, all sha256-pinned).
- `flock -w 900 /tmp/o3e-heavy.lock nice -n 19 uv pip install --no-deps --require-hashes --link-mode copy --index-url https://pypi.org/simple --extra-index-url https://download.pytorch.org/whl/rocm10.0 --index-strategy unsafe-best-match -r requirements.filtered.lock` (log: install.log)
- Hashes were verified by uv (--require-hashes) at install; no wheel code was executed other than the installed packages. The `rocm` meta package may have been built from an sdist by uv (build backend ran; it is a PyPI/AMD-published package, not audited).
- MANIFEST.json: 47 entries, url + sha256 + bytes. torch/torchvision/triton from download(-r2).pytorch.org, rocm-sdk-* from stable.repo.amd.com (index-linked; sha256 there is the lock hash, index gave no fragment), rest from files.pythonhosted.org. `rocm` has url null (not matched; sdist). Total download LOCAL-MEASURED by HEAD sizes: 2.99 GB (< 12 GB).
- Disk: env 6.9 GB installed. The uv cache (18 GB) was deleted afterwards.

## Verified (CPU only)
`python -I -c` import of all six packages OK; CPU matmul OK; torch.version.hip = 7.15.26333; arch list includes gfx1100.
## NOT tested
- torch.cuda.is_available(): not queried, because gpu_busy.sh reported "busy: BeamNG process" at check time. No GPU access, no kernels, no tensors on the GPU.
- Actual gfx1100 execution, transformers model loading, torchvision ops.
- Install of the GPU run under the HIP runtime vs. system ROCm 10.1.0 driver mismatch: unknown until the first smoke test.

## GPU smoke
`tools/eval/gpu_smoke.py`: needs `--i-have-the-gpu-slot`, then runs gpu_busy.sh (only exit 1 = free passes; 0, other codes, missing script all refuse), writes one-line note to ~/bnge-tests/open3d-handoff/gpu-job.txt and deletes it in `finally`, nice 19, 8 GB VRAM cap, 1024x1024 matmul checked against the CPU result. torch is imported only after the guards pass.
Run: `<data>/envs/torch/venv/bin/python tools/eval/gpu_smoke.py --i-have-the-gpu-slot`
Guard tests: `python3 -m unittest compiler.tests.test_gpu_smoke` (5 pass; they check no torch import and no note file on refusal). The matmul path itself is untested. The busy check is only at start; the script does not poll during its (seconds-long) run.
No commits made.
