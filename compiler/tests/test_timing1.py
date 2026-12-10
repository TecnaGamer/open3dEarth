"""Build timing: the run time is recorded in a sibling file, never inside the output directory (outputs stay byte-identical)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "compiler" / "adapters")]
from beamng import run as RUN  # noqa: E402


class TimingTests(unittest.TestCase):
    def test_sibling_file_not_inside_output(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "build_x"
            out.mkdir()
            (out / "keep.txt").write_text("x")
            RUN._write_timing(str(out), "o3e_test", 12.34, 10.0, True)
            rec = json.loads((Path(t) / "build_x.build_timing.json").read_text())
            self.assertEqual(rec["level"], "o3e_test")
            self.assertEqual(rec["wall_seconds"], 12.3)
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["keep.txt"])   # output dir untouched

    def test_second_run_overwrites(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "b"
            out.mkdir()
            RUN._write_timing(str(out), "l", 1.0, 1.0, False)
            RUN._write_timing(str(out), "l", 2.0, 1.5, False)
            self.assertEqual(json.loads((Path(t) / "b.build_timing.json").read_text())["wall_seconds"], 2.0)


if __name__ == "__main__":
    unittest.main()
