"""TORCH-1 GPU smoke test: one tiny matmul on the shared GPU. Does nothing on the GPU unless explicitly allowed.

Run only with the torch env: <data>/envs/torch/venv/bin/python tools/eval/gpu_smoke.py --i-have-the-gpu-slot
Guards (all must pass before torch is even imported): the flag, then gpu_busy.sh (exit 1 = free; exit 0 = busy;
anything else = refuse). A one-line note is written to ~/bnge-tests/open3d-handoff/gpu-job.txt for the run and removed
after. VRAM is capped at 8 GB, nice 19 is applied to this process."""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

BUSY_SCRIPT = Path.home() / "open3dearth-data/tools/gpu_busy.sh"
NOTE = Path.home() / "bnge-tests/open3d-handoff/gpu-job.txt"
VRAM_CAP_BYTES = 8 * 1024 ** 3


class GpuRefused(RuntimeError):
    pass


def check_allowed(flag: bool, busy_script: Path = BUSY_SCRIPT) -> None:
    """Raise GpuRefused unless the flag is set and gpu_busy.sh says free (exit 1)."""
    if not flag:
        raise GpuRefused("refusing: pass --i-have-the-gpu-slot (GPU not touched)")
    try:
        r = subprocess.run([str(busy_script)], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GpuRefused(f"refusing: cannot run {busy_script}: {e}")
    if r.returncode != 1:
        raise GpuRefused(f"refusing: GPU busy or guard failed (exit {r.returncode}): {r.stdout.strip()}")


def run(flag: bool, busy_script: Path = BUSY_SCRIPT, note: Path = NOTE) -> dict:
    check_allowed(flag, busy_script)
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("open3dearth TORCH-1 smoke: one 1024x1024 matmul, under 1 minute, under 1 GB VRAM\n")
    try:
        os.nice(19)
        import torch  # imported only after the guards pass
        if not torch.cuda.is_available():
            raise GpuRefused("torch.cuda.is_available() is False")
        total = torch.cuda.get_device_properties(0).total_memory
        torch.cuda.set_per_process_memory_fraction(min(1.0, VRAM_CAP_BYTES / total))
        t0 = time.time()
        a = torch.randn(1024, 1024, device="cuda")
        b = torch.randn(1024, 1024, device="cuda")
        c = (a @ b).cpu()
        ref = a.cpu() @ b.cpu()
        err = float((c - ref).abs().max())
        return {"device": torch.cuda.get_device_name(0), "hip": torch.version.hip, "max_abs_err": err,
                "seconds": round(time.time() - t0, 2), "ok": err < 1e-2}
    finally:
        note.unlink(missing_ok=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--i-have-the-gpu-slot", action="store_true", dest="slot")
    args = ap.parse_args(argv)
    try:
        print(run(args.slot))
    except GpuRefused as e:
        print(e, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
