"""Offline reader parity. Mirror the locked workspace and standalone benchmark into scratch."""
import ctypes
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from compiler.tests.r25_lint import preflight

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
    target_dir = Path(os.environ.get("CARGO_TARGET_DIR", work / "target")).resolve()
    native = ROOT / "native"
    for name in ("Cargo.toml", "Cargo.lock"):
        shutil.copyfile(native / name, work / name)
    for name in ("o3e-core", "o3e-reader", "o3e-bench"):
        shutil.copytree(native / name, work / name, ignore=shutil.ignore_patterns("target", ".git"))

    def cargo(cmd, *args, crate=work):
        run("node", "--input-type=module", "-e",
            "import {checkHold} from './bench_kernels.mjs'; checkHold()", cwd=JS)
        lock = ["--locked"] if crate == work else []
        preflight(crate)
        run("cargo", cmd, "--offline", *lock, "-j1", "--release", "--target-dir", target_dir,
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
    cargo("build", *pkg, "--bin", "r2_digest", "--bin", "r2_geo", "--bin", "r2_blob")
    return target_dir / "release", target_dir / TARGET / "release"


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


def test_geometry_review_vectors(builds):
    # Cargo tests on both targets assert these same values on these same files.
    run("node", "--input-type=module", "-e", """
        import assert from 'node:assert/strict';
        import {readFileSync} from 'node:fs';
        import {decodeGeo2} from './geo2_decode.mjs';
        import {decodeNames, gpuMesh} from './geom_decode.mjs';
        import {hgrdDecode} from './geom_l0.mjs';
        const fixture = name => readFileSync(process.argv[1] + '/' + name);
        const g = decodeGeo2(fixture('recent.geo2')), m = g.meshes[0];
        assert.deepEqual([...m.T], [0,1,2,1,0,0]);
        assert.equal(m.UV[0], 16777217);
        assert.equal(g.uvUnits, 10000);
        assert.equal(gpuMesh(m, g.qUm, g.uvUnits).uv[0], 1677.7216796875);
        assert.deepEqual(decodeNames(fixture('bom.gmat')), ['soil']);
        assert.deepEqual(hgrdDecode(fixture('bom.hgrd')).map(m => m.material), ['soil']);
    """, ROOT / "native/o3e-reader/tests/fixtures", cwd=JS)


def test_tile_abi(builds):
    _, wasm = builds
    run("node", JS / "r2_tile_test.mjs", wasm / "o3e_reader.wasm", timeout=120)


def test_core_worker(builds):
    _, wasm = builds
    site = Path.home() / "open3dearth-data/instr5/site/tiles/fellspoint/5b04c17b6c86582b"
    run("node", JS / "r2_worker_test.mjs", wasm / "o3e_reader.wasm",
        *([site] if site.exists() else []), timeout=120)


def test_tile_blobs(builds):
    native, wasm = builds
    site = Path.home() / "open3dearth-data/instr5/site/tiles/fellspoint/5b04c17b6c86582b"
    if not site.exists():
        pytest.skip("Fells build 5b04c17b6c86582b unavailable")
    run("node", JS / "r2_blob_dump.mjs", wasm / "o3e_reader.wasm", native / "r2_blob",
        site, timeout=300)
