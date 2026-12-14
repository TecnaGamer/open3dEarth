import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth")
from compiler.ops import toy
from compiler.tests.test_terrain1 import fstroke, X0, Y0
from compiler.tests.test_terrain3 import Toy3
from compiler.real import pipeline_real as PR
from compiler.ops.schema import OpsError
root = Path(tempfile.mkdtemp(dir="/tmp", prefix="det-"))
rp0 = toy.make_toy(root)
Toy3.root = root; Toy3.region = json.loads(rp0.read_text())
spec = json.loads(sys.argv[1])
strokes = [fstroke(f"t{i:04d}", **kw) for i, kw in enumerate(spec, 1)]
rp = Toy3.pin.__func__(Toy3, "x", strokes)
try:
    r = PR.compile_region(rp, root / "out_x", root)
    m = json.loads((Path(r["release_dir"]) / "manifest.json").read_bytes())
    print("COMMITTED", m["verification"]["stats"])
except OpsError as e:
    print("REFUSED", e.code)
    for p in (getattr(e, "problems", None) or [])[:12]:
        print("  ", p.get("code"), p.get("message")[:260])
print("root", root)
