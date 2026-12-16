"""Offline reader parity. Mirror the locked workspace and standalone benchmark into scratch."""
import ctypes
import hashlib
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "compiler/instr/js"
TARGET = "wasm32-unknown-unknown"
pytestmark = [pytest.mark.skipif(not shutil.which(tool), reason=f"{tool} unavailable")
              for tool in ("cargo", "node", "rustc")]


def run(*args, cwd=ROOT, **kwargs):
    return subprocess.run(["nice", "-n", "19", *args], cwd=cwd, check=True, **kwargs)


@pytest.fixture(scope="module")
def builds(tmp_path_factory):
    # rustc prints a prospective path even if the target has never been installed.
    libdir = run("rustc", "--print", "target-libdir", "--target", TARGET,
                 stdout=subprocess.PIPE, text=True).stdout.strip()
    if not any(Path(libdir).glob("libstd-*.rlib")):
        pytest.skip(f"{TARGET} standard library unavailable")
    work = tmp_path_factory.mktemp("reader")
    native = ROOT / "native"
    for name in ("Cargo.toml", "Cargo.lock"):
        shutil.copyfile(native / name, work / name)
    for name in ("o3e-core", "o3e-reader", "o3e-bench"):
        shutil.copytree(native / name, work / name, ignore=shutil.ignore_patterns("target", ".git"))

    def cargo(cmd, *args, crate=work):
        run("node", "--input-type=module", "-e",
            "import {checkHold} from './bench_kernels.mjs'; checkHold()", cwd=JS)
        lock = ["--locked"] if crate == work else []
        run("cargo", cmd, "--offline", *lock, "-j1", "--release", "--target-dir", work / "target",
            *args, cwd=crate)

    pkg = ("-p", "o3e-reader", "--features", "harness")
    wasm = ("--target", TARGET)
    cargo("test", *pkg)
    runner = JS / "r2_runner.mjs"
    cargo("test", *pkg, *wasm, "--lib", "--tests", "--config",
          f'target.{TARGET}.runner = ["node", "{runner}"]')
    for target in ((), wasm):
        cargo("build", *pkg, *target, "--lib")
        cargo("build", *target, crate=work / "o3e-bench")
    cargo("build", *pkg, "--bin", "r2_digest", "--bin", "r2_geo")
    return work / "target/release", work / "target" / TARGET / "release"


def test_reader(builds):
    native, wasm = builds
    site = Path.home() / "open3dearth-data/instr5/site/tiles/fellspoint/5b04c17b6c86582b"
    run("node", JS / "r2_digest.mjs", wasm / "o3e_reader.wasm", native / "r2_digest",
        *([site] if site.exists() else []))
    if not site.exists():
        pytest.skip("Synthetic parity passed, Fells build 5b04c17b6c86582b unavailable")


def test_kernels(builds):
    native, wasm = builds
    bench = ctypes.CDLL(str(native / "libo3e_bench.so"))
    bench.arena.restype = bench.output.restype = ctypes.c_void_p
    bench.run.argtypes = (ctypes.c_uint32, ctypes.c_size_t)
    bench.run.restype = None
    # Pinned by test_r0bench.py, also catches a shared fixture change.
    digests = (
        "14f57579b121a4435245a1bea8dd23c61121fb1e413ca6fd0a5514999c817f44",
        "ae8c57fc5706d57da50fa515fb27b384967a720328f5b76f71f983f21fd2d23b",
        "876a2a2e05f09a30490ff4875b95e4404ccba3241d0ab343d622b1b507ea4203",
    )
    for k, digest in enumerate(digests, 1):
        data = run("node", JS / "r2_kernels.mjs", wasm / "o3e_bench.wasm", str(k),
                   stdout=subprocess.PIPE).stdout
        assert 0 < len(data) <= 172000 * 64
        ctypes.memmove(bench.arena(), data, len(data))
        bench.run(k, len(data))
        output = ctypes.string_at(bench.output(), 172000 * 16)
        assert hashlib.sha256(output).hexdigest() == digest
        run("node", JS / "r2_kernels.mjs", wasm / "o3e_bench.wasm", str(k), "check",
            input=output)


def test_geometry(builds):
    native, wasm = builds
    site = Path.home() / "open3dearth-data/instr5/site/tiles/fellspoint/5b04c17b6c86582b"
    run("node", JS / "r2_geo_dump.mjs", wasm / "o3e_reader.wasm", native / "r2_geo",
        *([site] if site.exists() else []))
    if not site.exists():
        pytest.skip("Geometry vectors and hostile bodies passed, Fells build unavailable")
