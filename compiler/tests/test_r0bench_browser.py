"""R0-wasm-browser: the R0-bench kernels in headless Chromium workers (short smoke run plus fail-first).

Skips when Chromium, an unprivileged loopback-only network namespace, the wasm32 target or the INSTR-5 site is
missing. The browser runs without GPU, at nice 19, inside `unshare --net` (no network beyond 127.0.0.1). Cargo output
and browser profiles stay in tmp_path. The full measurement is research/places/r0/wasm_browser/NOTES.txt."""
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "compiler/instr/js"
SITE = Path(os.environ.get("O3E_INSTR5_SITE", Path.home() / "open3dearth-data/instr5/site"))
DIGESTS = [
    "14f57579b121a4435245a1bea8dd23c61121fb1e413ca6fd0a5514999c817f44",
    "ae8c57fc5706d57da50fa515fb27b384967a720328f5b76f71f983f21fd2d23b",
    "876a2a2e05f09a30490ff4875b95e4404ccba3241d0ab343d622b1b507ea4203",
]


def _netns_ok():
    if not (shutil.which("unshare") and shutil.which("ip") and shutil.which("setpriv")):
        return False
    r = subprocess.run(["unshare", "--map-current-user", "--keep-caps", "--net", "sh", "-c", "ip link set lo up"],
                       capture_output=True)
    return r.returncode == 0


pytestmark = pytest.mark.skipif(
    not (shutil.which("chromium") and shutil.which("cargo") and (SITE / "tiles").is_dir() and _netns_ok()),
    reason="needs chromium, cargo (wasm32 target), the INSTR-5 site and an unprivileged network namespace")


@pytest.fixture(scope="module")
def builds(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("wasm")
    crate = tmp / "bench"
    (crate / "src").mkdir(parents=True)
    for file in ("Cargo.toml", "src/lib.rs"):
        shutil.copyfile(ROOT / "native/o3e-bench" / file, crate / file)
    target = "wasm32-unknown-unknown"
    for mode, flag in (("scalar", "-"), ("simd", "+")):
        for checks in ("on", "off"):
            subprocess.run(["nice", "-n", "19", "cargo", "rustc", "--offline", "--release", "--lib", "-j2", "--target",
                            target, "--target-dir", tmp / "target", "--", "-C", f"target-feature={flag}simd128",
                            "-C", f"overflow-checks={checks}"], cwd=crate, check=True)
            shutil.copyfile(tmp / "target" / target / "release/o3e_bench.wasm", tmp / f"{mode}-{checks}.wasm")
    return tmp


def drive(builds, out, *extra):
    prof = out / "prof"
    prof.mkdir(parents=True, exist_ok=True)
    cmd = ("ip link set lo up && exec setpriv --inh-caps=-all --ambient-caps=-all nice -n 19 node bench_browser_run.mjs "
           f"--browser chromium --wasm '{builds}' --site '{SITE}' --out '{out}' --profiles '{prof}' "
           "--restarts 1 --rounds 1 --pairs 6 --warmups 2 --tile-warm 1 " + " ".join(extra))
    r = subprocess.run(["unshare", "--map-current-user", "--keep-caps", "--net", "sh", "-c", cmd], cwd=JS,
                       capture_output=True, text=True, timeout=300)
    assert not any(prof.iterdir()), "browser profile left behind"
    return r


def test_short_browser_run(builds, tmp_path):
    r = drive(builds, tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    s = json.loads((tmp_path / "chromium/summary.json").read_text())
    assert s["meta"]["isolated"] and s["meta"]["restarts"] == 1
    assert len(s["rows"]) == 12 and all(x["warmRatio"]["median"] > 0 for x in s["rows"])
    raw = json.loads((tmp_path / "chromium/restart0.json").read_text())
    assert {u["hash"] for u in raw["B"] if u["k"] == 3} == {DIGESTS[2]}
    assert [u["hashes"] for u in raw["A"]] == [DIGESTS] * 3
    assert {t["id"] for t in raw["tiles"]} and all(t["hash"] for t in raw["tiles"])


def test_wrong_digest_voids_run(builds, tmp_path):
    # Fail-first: one pinned digest perturbed -> the run is void (exit 2), no summary is written.
    bad = DIGESTS[:2] + ["0" + DIGESTS[2][1:]]
    r = drive(builds, tmp_path, "--expect", ",".join(bad))
    assert r.returncode == 2 and "VOID" in r.stdout, r.stdout + r.stderr
    assert not (tmp_path / "chromium/summary.json").exists()


def test_verify_restart_rejects_missing_phases():
    subprocess.check_call(["nice", "-n", "19", "node", "--input-type=module", "-e", """
      import assert from 'node:assert/strict';
      import {verifyRestart, DIGESTS} from './bench_browser_run.mjs';
      const ok = {errors: [], A: [{impl: 'js', hashes: DIGESTS}], B: [{k: 3, impl: 'js', hash: DIGESTS[2]}],
                  C: [{k: 1, hashes: {js: DIGESTS[0], 'scalar-on': DIGESTS[0]}}]};
      assert.deepEqual(verifyRestart(ok, DIGESTS), []);
      assert.ok(verifyRestart({...ok, C: []}, DIGESTS).includes('missing phases'));
      assert.ok(verifyRestart({...ok, C: [{k: 1, hashes: {js: DIGESTS[1]}}]}, DIGESTS).length === 1);
      assert.ok(verifyRestart({...ok, errors: ['x']}, DIGESTS).length === 1);
    """], cwd=JS)
