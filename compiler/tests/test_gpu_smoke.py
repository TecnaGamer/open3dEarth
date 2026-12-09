"""TORCH-1: the GPU smoke script must refuse (and not import torch or write a note) without the flag or when busy."""
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "eval"))
import gpu_smoke  # noqa: E402


def fake(d, code):
    p = Path(d) / "gpu_busy.sh"
    p.write_text(f"#!/bin/sh\nexit {code}\n")
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return p


class GuardTest(unittest.TestCase):
    def test_no_flag(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(gpu_smoke.GpuRefused):
                gpu_smoke.check_allowed(False, fake(d, 1))

    def test_busy_refuses_without_side_effects(self):
        with tempfile.TemporaryDirectory() as d:
            note = Path(d) / "n" / "gpu-job.txt"
            for code in (0, 2, 127):
                with self.assertRaises(gpu_smoke.GpuRefused):
                    gpu_smoke.run(True, fake(d, code), note)
            self.assertFalse(note.exists())
            self.assertNotIn("torch", sys.modules)

    def test_missing_script_refuses(self):
        with self.assertRaises(gpu_smoke.GpuRefused):
            gpu_smoke.check_allowed(True, Path("/nonexistent/gpu_busy.sh"))

    def test_free_passes_guard(self):
        with tempfile.TemporaryDirectory() as d:
            gpu_smoke.check_allowed(True, fake(d, 1))

    def test_cli_without_flag(self):
        self.assertEqual(gpu_smoke.main([]), 2)


if __name__ == "__main__":
    unittest.main()
