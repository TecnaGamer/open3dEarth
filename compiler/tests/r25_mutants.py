"""Offline, sequential R2-5b mutation replay. Production files stay untouched."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
WORK = Path("/tmp/claude-1000/r25b")
TARGET = Path("/tmp/claude-1000/r25b-target")
NICE = ["nice", "-n", "19", "taskset", "-c", "15"]
TEST = ROOT / "compiler/tests/test_r25b_decode.mjs"
PATCHES = ROOT / "compiler/tests/r25_mutants/5b"
CASES = {
    "1": ("F", "1", r"F/\d+/FACD .* js=[0-9a-f]{16} rust=[0-9a-f]{16} failingBuildings=\d+"),
    "2": ("F", "1", r"F/\d+/FACD .* js=8000000000000000 rust=0000000000000000 failingBuildings=\d+"),
    "3": ("F", "1", r"F/1/FACD expected=success got=400 failingBuildings=1177 refusedTiles=24"),
    "4a": ("helpers", "5", r"helpers .* js=116 rust=102"),
    "4b": ("helpers", "5", r"helpers .* js=45 rust=116"),
    "5": ("tie", "1", r"tie/BSHL .* js=[0-9a-f]{16} rust=[0-9a-f]{16} failingBuildings=1"),
    "6": ("reload", "4", "sha-first expected=404 got=601"),
    "7": ("tie", "1", "tie/BSHL expected=success got=402 failingBuildings=1 refusedTiles=1"),
    "8": ("fault", "4", "segment-mismatch expected=408 got=304"),
    "9": ("hostile", "1", r"BOM .* js=2 rust=5"),
    "10": ("hostile", "1", "depth64 expected=success got=401 refusedTiles=1"),
}


def build(directory):
    env = dict(os.environ, CARGO_TARGET_DIR=str(TARGET), TMPDIR=str(WORK))
    subprocess.run(NICE + ["cargo", "build", "--locked", "--release", "-p", "o3e-reader",
                          "--features", "r25-harness", "--bin", "r25_decode", "--offline", "-j1"],
                   cwd=directory, check=True, env=env)
    exe = TARGET / "release/r25_decode"
    return exe, hashlib.sha256(exe.read_bytes()).hexdigest()[:16]


def check(exe, mode):
    return subprocess.run(NICE + ["node", str(TEST), mode, str(exe)], cwd=ROOT,
                          capture_output=True, text=True, timeout=180)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--slice", choices=["5b"], required=True)
    parser.parse_args()
    broken = False
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        directory = Path(tmp)
        for item in ["Cargo.lock", "Cargo.toml"]:
            shutil.copyfile(ROOT / "native" / item, directory / item)
        for item in ["o3e-reader", "o3e-core"]:
            shutil.copytree(ROOT / "native" / item, directory / item)
        for key, (mode, test, expected) in CASES.items():
            label = "M5b-" + key
            patch = PATCHES / (label + ".patch")
            path = directory / patch.read_text().splitlines()[0].removeprefix("--- a/")
            original = path.read_bytes()
            try:
                subprocess.run(["patch", "--batch", "--fuzz=0", "--silent", "-p1", "-i", str(patch)],
                               cwd=directory, check=True)
                exe, digest = build(directory)
                if key == "5":
                    real = check(exe, "round")
                    pattern = r"DIFF F/\d+/BSHL .* js=[0-9a-f]{16} rust=[0-9a-f]{16} failingBuildings=67"
                    if real.returncode != 1 or not re.fullmatch(pattern, real.stderr.strip()):
                        print(label, "BROKEN F", real.stderr[:500], flush=True)
                        broken = True
                    else:
                        print(label, "KILLED T-5b-1 F", digest, real.stderr.strip(), flush=True)
                p = check(exe, mode)
                if p.returncode == 0:
                    print(label, "SURVIVED", flush=True)
                    broken = True
                elif p.returncode == 1 and re.fullmatch("DIFF " + expected, p.stderr.strip()):
                    print(label, "KILLED T-5b-" + test, mode, digest, p.stderr.strip(), flush=True)
                else:
                    print(label, "BROKEN", p.stderr[:500], flush=True)
                    broken = True
            except (subprocess.SubprocessError, OSError) as e:
                print(label, "BROKEN", e, flush=True)
                broken = True
            finally:
                path.write_bytes(original)
        exe, digest = build(directory)
        for mode in dict.fromkeys(["round", *(c[0] for c in CASES.values())]):
            p = check(exe, mode)
            if p.returncode != 0:
                raise RuntimeError("clean control failed " + mode + " " + p.stderr[:500])
        print("clean PASS", digest, flush=True)
    if broken:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
