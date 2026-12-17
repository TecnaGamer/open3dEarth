"""Offline, sequential R2-5b/5c/6a/6b/6c/6d/6e mutation replay. Production files stay untouched."""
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
    extra = {"6a": ["--rect"], "6b": ["--arch"], "6c": ["--proj"], "6d": ["--integrated"]}.get(PATCHES.name, [])
    return subprocess.run(NICE + ["node", str(TEST), mode, str(exe), *extra], cwd=ROOT,
                          capture_output=True, text=True, timeout=180)


def walls(directory):
    """Use the untouched wasm as the fixed reference even for the native sin edit."""
    float_diff = r"record=\d+ tag=\d+\.\d+ float=\d+ js=[0-9a-f]{16} rust=[0-9a-f]{16}"
    header = r"record=\d+ tag=\d+\.\d+ header=\d+ js=\d+ rust=\d+"
    cases = {
        "1": ("F", "A", float_diff),
        "2": ("V F", "A", float_diff),
        "3": ("F", "B", r"material=\d+ index=\d+ js=\d+ rust=\d+"),
        "4": ("F", "B", r"material=\d+ nameByte=\d+ js=\d+ rust=\d+"),
        "5": ("V", "B", r"materials js=5 rust=4"),
        "6": ("F V", "A", float_diff),
        "7": ("V", "A", float_diff),
        "8": ("V", "A", header),
        "planar": ("probe", "A", float_diff),
        "tie": ("probe", "A", float_diff),
        "stone": ("probe", "A", header),
        "faces": ("probe", "A", float_diff),
        "normal": ("probe", "A", float_diff),
        "clip": ("F", "A", header+"|"+float_diff),
        "pivot": ("F", "A", float_diff),
        "arc": ("F", "A", header),
        "own": ("V", "A", header+"|"+float_diff),
        "foreign": ("V", "A", header+"|"+float_diff),
        "pick": ("hostile", "A", header+"|"+float_diff),
        "merge": ("hostile", "A", header+"|"+float_diff),
        "steps": ("V", "A", header),
        "group": ("F", "A", float_diff),
    }
    rect = PATCHES.name == "6a"
    if rect:
        # Only a mismatch at the affected writer on the named input counts.
        def at(pattern, part):
            return pattern.replace(r"tag=\d+\.\d+", rf"tag={part}\.0")

        cases = {
            "1": ("F", "A", at(float_diff, 39)),
            "2": ("F", "A", at(float_diff, 40).replace(
                "js=[0-9a-f]{16} rust=[0-9a-f]{16}", "js=8000000000000000 rust=0000000000000000")),
            "3": ("F", "A", at(float_diff, 38)),
            "3a": ("F", "A", at(float_diff, 38)),
            # Also run the isolated jack-arch edit on F for the census.
            # Require the valid jack-101 witness regardless of the F result.
            "3b": ("F V", "A", at(float_diff, 15)),
            "zone": ("V", "A", at(header, 10)),
            "sides": ("hostile", "A", r"record=9 tag=13\.0 header=\d+ js=13 rust=12"),
            "sill": ("hostile", "A", r"record=4 tag=12\.0 header=\d+ js=12 rust=10"),
            "transom": ("hostile", "A", r"record=13 tag=12\.0 header=\d+ js=12 rust=13"),
        }
    arch = PATCHES.name == "6b"
    proj = PATCHES.name == "6c"
    if arch or proj:
        def tagged(pattern, tag):
            return pattern.replace(r"tag=\d+\.\d+", "tag=" + re.escape(tag))

    if arch:
        cases = {
            "1": ("F V", "A", tagged(float_diff, "10.1")),
            "2": ("F", "A", tagged(float_diff, "10.1")),
            "edge": ("V", "A", tagged(header, "23.2")),
            "spring": ("V", "A", tagged(header, "23.3")),
            "column": ("F", "A", tagged(float_diff, "24.0")),
            "ring": ("F", "A", tagged(float_diff, "22.0")),
            "transom": ("V", "A", tagged(header, "25.1")),
            "chord": ("V", "A", tagged(float_diff, "23.1")),
        }
    if proj:
        cases = {
            "1": ("V", "A", tagged(float_diff, "30.0")),
            "2": ("V", "A", tagged(float_diff, "32.0")),
            "sill": ("V", "A", tagged(float_diff, "32.0")),
            "edge": ("V", "A", tagged(float_diff, "32.0")),
            "inset": ("V", "A", tagged(float_diff, "32.1")),
            "rail": ("V", "A", tagged(float_diff, "31.0")),
            "repeat": ("V", "A", tagged(float_diff, "32.0")),
            "dentil": ("F", "A", tagged(float_diff, "35.0")),
            "bracket": ("F", "A", tagged(float_diff, "34.0")),
            "max": ("hostile", "A", r"record=24 tag=1\.0 header=\d+ js=0 rust=8"),
            "guard": ("guard", "A", "expected=success got=412,412,success,success"),
        }
    integrated = PATCHES.name == "6d"
    if integrated:
        cases = {
            "1": ("F", "C", r"byte=[1-9]\d* js=[0-9a-f]{8} rust=[0-9a-f]{8}"),
            "2-order": ("F", "C", r"byte=[1-9]\d* js=[0-9a-f]{8} rust=[0-9a-f]{8}"),
            "owner-order": ("owners", "D", "partition expected=1,0,2 got=0,2,1"),
            "owner-swap": ("owners", "D", "triangle=0 expected=0 got=2"),
            "2-empty": ("zones", "C", "byte=0 js=04000000 rust=05000000"),
        }
    features = PATCHES.name == "6e"
    if features:
        cases = {
            "1": ("owners F V", "D", "1"),
            "shift": ("owners", "D", "2"),
            "swap": ("owners", "D", "2"),
        }
    import runpy
    runpy.run_path(str(ROOT / "compiler/tests/r25_lint.py"))["preflight"](directory)
    pin = TARGET / "wasm32-unknown-unknown/release/o3e_reader.wasm"
    if features:
        pin = WORK / "harness.wasm"
    reference = hashlib.sha256(pin.read_bytes()).digest()
    broken = False
    for key, (modes, level, expected) in cases.items():
        label = f"M{PATCHES.name}-{key}"
        patch = PATCHES / (label + ".patch")
        path = directory / patch.read_text().splitlines()[0].removeprefix("--- a/")
        original = path.read_bytes()
        try:
            subprocess.run(["patch", "--batch", "--fuzz=0", "--silent", "-p1", "-i", str(patch)],
                           cwd=directory, check=True)
            exe, digest = build(directory)
            killed = False
            for mode in modes.split():
                test = "T-5c-1b" if level == "B" else "T-5c-1"
                if rect or arch or proj:
                    test = {"F": "T-6x-1", "V": "T-6x-2", "hostile": "T-6x-4", "guard": "T-6x-4"}[mode]
                p = check(exe, mode)
                pattern = (r"DIFF " + (r"F/\d+" if mode == "F" else mode) + r" building=\d+" +
                           (r" fixture=[A-Za-z0-9-]+" if mode == "V" else "") +
                           " " + level + " (" + expected + r") failingBuildings=[1-9]\d*")
                if integrated:
                    test = "T-6d-1"
                    pattern = r"DIFF " + (r"F/\d+" if mode == "F" else mode) + " C " + expected
                    if mode == "owners":
                        test = "T-6d-2"
                        pattern = "DIFF owners D0 " + expected
                if features:
                    test = "T-6e-1"
                    name = r"F/\d+" if mode == "F" else "valid" if mode == "V" else "owners"
                    witness = (f"draw=0 triangle=0 expected=0 got={expected}" if mode == "owners" else
                               r"draw=\d+ triangle=\d+ expected=\d+ got=\d+")
                    pattern = f"DIFF {name} D0 {witness} failingBuildings=[1-9]"+r"\d*"
                if proj and mode == "guard":
                    pattern = r"DIFF guard building=1 A " + expected + " failingBuildings=2"
                if proj and mode == "hostile":
                    pattern = pattern.replace(r" building=\d+", " building=11")
                if proj and mode == "V":
                    witness = {"1": "tie-0", "2": "box2-0", "sill": "equalSill-0", "edge": "edgeBox-0",
                               "inset": "round1-0", "rail": "round-0", "repeat": "repeat-13"}[key]
                    pattern = pattern.replace(r"fixture=[A-Za-z0-9-]+", "fixture="+witness)
                if arch and mode == "V":
                    witness = {"1": "archTop-0", "edge": "portalEdge-0", "spring": "portalEdge-0",
                               "transom": "archBar-0", "chord": "portal-0"}[key]
                    pattern = pattern.replace(r"fixture=[A-Za-z0-9-]+", "fixture="+witness)
                if label == "M6a-zone":
                    pattern = pattern.replace(r"fixture=[A-Za-z0-9-]+", "fixture=painted-0")
                if label == "M6a-3b" and mode == "V":
                    pattern = pattern.replace(r"fixture=[A-Za-z0-9-]+", "fixture=jack-101")
                if rect and mode == "hostile":
                    ordinal = {"sill": 5, "transom": 6, "sides": 7}[key]
                    pattern = pattern.replace(r" building=\d+", f" building={ordinal}")
                if p.returncode == 0 and "clean PASS "+mode in p.stdout:
                    print(label, "SURVIVED", test, mode, digest, flush=True)
                    if (rect or arch or proj or features) and (label, mode) not in {("M6a-3b", "F"), ("M6b-1", "F")}:
                        broken = True
                elif p.returncode == 1 and re.fullmatch(pattern, p.stderr.strip()):
                    print(label, "KILLED", test, mode, digest, p.stderr.strip(), flush=True)
                    killed = True
                else:
                    print(label, "BROKEN", mode, p.stderr[:400], flush=True)
                    broken = True
            if not killed:
                broken = True
        except (subprocess.SubprocessError, OSError) as e:
            print(label, "BROKEN", e, flush=True)
            broken = True
        finally:
            path.write_bytes(original)
    exe, digest = build(directory)
    for mode in ("clean",) if integrated or features else ("V", "F", "probe", "hostile") + (("guard",) if proj else ()):
        p = check(exe, mode)
        if p.returncode or "clean PASS "+mode not in p.stdout:
            raise RuntimeError("clean control failed " + mode + " " + p.stderr[:400])
    assert hashlib.sha256(pin.read_bytes()).digest() == reference
    print("clean PASS", digest, "oracle", reference.hex(), flush=True)
    if broken:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--slice", choices=["5b", "5c", "6a", "6b", "6c", "6d", "6e"], required=True)
    global WORK, TARGET, PATCHES, TEST
    args = parser.parse_args()
    if args.slice in ("5c", "6a", "6b", "6c", "6d", "6e"):
        WORK = Path("/tmp/claude-1000/r2"+args.slice)
        TARGET = WORK.with_name(WORK.name+"-target")
        PATCHES = PATCHES.with_name(args.slice)
        TEST = TEST.with_name("test_r25c_walls.mjs")
        if args.slice == "6e":
            TARGET = WORK / "mutations"
            TEST = TEST.with_name("test_r26e.mjs")
    broken = False
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        directory = Path(tmp)
        for item in ["Cargo.lock", "Cargo.toml"]:
            shutil.copyfile(ROOT / "native" / item, directory / item)
        for item in ["o3e-reader", "o3e-core"]:
            shutil.copytree(ROOT / "native" / item, directory / item)
        if args.slice in ("5c", "6a", "6b", "6c", "6d", "6e"):
            return walls(directory)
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
