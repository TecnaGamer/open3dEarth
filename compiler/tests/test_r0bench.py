"""Local, registry-free READER-2 experiment. Keep all Cargo products in tmp_path."""
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "compiler/instr/js"


def node(*args):
    return subprocess.check_output(
        ["nice", "-n", "19", "/usr/bin/node", *args], cwd=JS, text=True
    )


def test_wrong_rounding_voids_run():
    node("--input-type=module", "-e", """
      import assert from 'node:assert/strict';
      import {fixture,javascript,checkHold} from './bench_kernels.mjs';
      import {hash,verify} from './bench_run.mjs';
      checkHold();
      const a=fixture(2), good=javascript(2,a), bad=javascript(2,a,0);
      good.run(); bad.run();
      assert.equal(good.out[0],2+(3<<16));
      assert.equal(good.out[3],0x3c023c00);
      assert.throws(()=>verify(hash(good.out),bad.out),/hash mismatch/);
    """)


def test_rectangles():
    node("--input-type=module", "-e", """
      import assert from 'node:assert/strict';
      import {paired} from './rect_count.mjs';
      const P=[0,0,0,2,0,0,2,1,0,0,1,0];
      const count=T=>paired({P,T});
      assert.equal(count([0,1,2,0,2,3]),2);
      assert.equal(count([0,2,3,0,1,2,0,1,2]),2);
      P[11]=0.2;
      assert.equal(count([0,1,2,0,2,3]),0);
      P[11]=0; P[6]=3;
      assert.equal(count([0,1,2,0,2,3]),0);
    """)


def test_benchmark(tmp_path):
    crate = tmp_path / "bench"
    (crate / "src").mkdir(parents=True)
    for file in ("Cargo.toml", "src/lib.rs"):
        shutil.copyfile(ROOT / "native/o3e-bench" / file, crate / file)
    target = "wasm32-unknown-unknown"
    for mode, flag in (("scalar", "-"), ("simd", "+")):
        for checks in ("on", "off"):
            node("--input-type=module", "-e",
                 "import {checkHold} from './bench_kernels.mjs';checkHold()")
            subprocess.run([
                "nice", "-n", "19", "cargo", "rustc", "--offline", "--release",
                "--lib", "-j2", "--target", target, "--target-dir", tmp_path / "target",
                "--", "-C", f"target-feature={flag}simd128", "-C", f"overflow-checks={checks}",
            ], cwd=crate, check=True)
            shutil.copyfile(tmp_path / "target" / target / "release/o3e_bench.wasm",
                            tmp_path / f"{mode}-{checks}.wasm")
    report = json.loads(node("bench_run.mjs", tmp_path))
    (tmp_path / "report.json").write_text(json.dumps(report))
    assert len(report["rows"]) == 12
    # Pin the first differential run so a shared fixture change is visible.
    digests = [
        "14f57579b121a4435245a1bea8dd23c61121fb1e413ca6fd0a5514999c817f44",
        "ae8c57fc5706d57da50fa515fb27b384967a720328f5b76f71f983f21fd2d23b",
        "876a2a2e05f09a30490ff4875b95e4404ccba3241d0ab343d622b1b507ea4203",
    ]
    for k, digest in enumerate(digests, 1):
        rows = [r for r in report["rows"] if r["k"] == k]
        assert len(rows) == 4 and {r["hash"] for r in rows} == {digest}
        assert all(r["warm"] > 0 and r["coldRatio"] > 0 for r in rows)
    assert report["ms"] < 5000
