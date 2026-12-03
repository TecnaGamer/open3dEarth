import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PY = sys.executable


def run_cli(*args, check=None):
    """Run `python3 -I compiler <args>` from the repo root in a fresh process. Returns (code, parsed stdout)."""
    p = subprocess.run([PY, "-I", "-B", "compiler", *map(str, args)], cwd=REPO, capture_output=True, text=True)
    try:
        out = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
    except ValueError:
        out = {"raw": p.stdout}
    if check is not None and p.returncode != check:
        raise AssertionError(f"exit {p.returncode} != {check}: {p.stdout}\n{p.stderr}")
    return p.returncode, out


def load_spec(name):
    from compiler import fixtures
    return fixtures.build(name)


def write_spec(spec, path):
    from compiler import fixtures
    Path(path).write_bytes(fixtures.encode(spec))
    return Path(path)


def release_files(release_dir):
    d = Path(release_dir)
    return {p.name: p.read_bytes() for p in sorted(d.iterdir())}


class TmpCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory(prefix="o3e-m0-")
        self.tmp = Path(self._td.name)

    def tearDown(self):
        self._td.cleanup()
