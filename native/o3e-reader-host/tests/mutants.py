"""M-EXEC. Isolate each source change from the checkout. Compile errors never count."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

native = Path(__file__).resolve().parents[2]
test = Path(__file__).with_name("faults.py")
# Explicit --target puts mutated artifacts under target/<triple>/, separate
# from the checkout's release/ even after an interrupted mutant build.
version = subprocess.check_output(["rustc", "-vV"], text=True)
triple = next(line.split()[1] for line in version.splitlines() if line.startswith("host:"))
host = Path(os.environ["CARGO_TARGET_DIR"]) / triple / "release/o3e-reader-host"
site = Path(sys.argv[1]).resolve()
main = "o3e-reader-host/src/main.rs"
index = "o3e-reader-host/src/site.rs"
tile = "o3e-reader/src/tile.rs"
cases = [
    ("manifest", index, "hex(&canonical::digest(&index)?) != pin_sha", "false", "bbox"),
    ("key", tile, "(c.level, c.x, c.y) != (level, x, y)", "false", "swap"),
    ("first-only", tile, "if let Some((x, y)) = xy {",
     "if let Some((x, y)) = xy.filter(|_| c.offset == obj.chunks[0].offset) {", "last-y"),
    ("ancillary", tile, "if let Some((x, y)) = xy {",
     'if let Some((x, y)) = xy.filter(|_| &c.tag != b"IDS ") {', "ids-only"),
    ("stored", main, "hex(&sha256(&stored)) != object.sha", "false", "stored"),
    ("tail", main, "remaining != 0 || ", "", "trailing"),
    ("stale", index, "s != &pin_sha", "false", "stale"),
    ("reflection", index, "det <= 0.", "false", "reflection"),
    ("root", main, "&object.root", "&bytes[32..64].try_into().unwrap()", "forged-root"),
]


def build(cwd):
    subprocess.run(["cargo", "build", "--offline", "--locked", "--release", "-j1",
                    "--target", triple, "-p", "o3e-reader-host"], cwd=cwd, check=True)


def run():
    return subprocess.run([sys.executable, "-I", test, host, site], text=True, capture_output=True)


with TemporaryDirectory() as scratch:
    copy = Path(scratch)
    for package in ("o3e-reader", "o3e-reader-host", "o3e-core"):
        shutil.copytree(native / package, copy / package, copy_function=shutil.copyfile)
    for file in ("Cargo.toml", "Cargo.lock"):
        shutil.copyfile(native / file, copy / file)
    build(copy)
    control = run()
    assert control.returncode == 0, control.stderr
    failed = []
    for name, relative, before, after, witness in cases:
        path = copy / relative
        original = path.read_text()
        assert original.count(before) == 1, name
        path.write_text(original.replace(before, after))
        build(copy)
        result = run()
        path.write_text(original)
        if not result.returncode:
            print(name, "SURVIVED", flush=True)
            failed.append(name)
        else:
            message = result.stderr.splitlines()[-1]
            assert message.startswith(f"AssertionError: {witness} expected ") and message.rstrip().endswith("got 0"), result.stderr
            print(name, "KILLED", message.removeprefix("AssertionError: ").strip(), flush=True)
    build(copy)
    control = run()
    assert control.returncode == 0, control.stderr
    print("clean PASS", len(cases)-len(failed), "killed", len(failed), "survived")
    assert not failed
