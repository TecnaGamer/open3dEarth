"""REVIEW3 probe: two disjoint legitimate strokes on open toy ground, through compile_region (the real gate)."""
import json, sys, time, tempfile
from pathlib import Path
sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth")
from compiler.ops import toy
from compiler.tests.test_terrain1 import X0, Y0
from compiler.tests.test_terrain1 import fstroke
from compiler.tests.test_terrain3 import Toy3
from compiler.real import pipeline_real as PR
from compiler.ops.schema import OpsError

root = Path(tempfile.mkdtemp(dir="/tmp", prefix="run-"))
rp0 = toy.make_toy(root)
Toy3.root = root; Toy3.region = json.loads(rp0.read_text())
cases = {
  "single_far": [fstroke("t0002", path=[[X0 + 265000, Y0 + 45000]], radius_mm=8000)],
  "two_disjoint": [fstroke(), fstroke("t0002", path=[[X0 + 265000, Y0 + 45000]], radius_mm=8000)],
}
only = sys.argv[1:] or list(cases)
for name in only:
    rp = Toy3.pin.__func__(Toy3, name, cases[name])
    t = time.time()
    try:
        r = PR.compile_region(rp, root / f"out_{name}", root)
        m = json.loads((Path(r["release_dir"]) / "manifest.json").read_bytes())
        print(name, "COMMITTED", m["verification"]["stats"], f"{time.time()-t:.1f}s")
    except OpsError as e:
        print(name, "REFUSED", e.code, str(e)[:300], [p.get("code") for p in (getattr(e, "problems", None) or [])][:5], f"{time.time()-t:.1f}s")
    except Exception as e:
        print(name, "RAISED", type(e).__name__, str(e)[:300], f"{time.time()-t:.1f}s")
print("root", root)
