import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth")
from compiler.ops import toy
from compiler.tests.test_terrain1 import fstroke
from compiler.tests.test_terrain3 import Toy3
from compiler.real import pipeline_real as PR
from compiler.verify import compare as C, laws as L
from compiler.ops.schema import OpsError
root = Path(tempfile.mkdtemp(dir="/tmp", prefix="ap-"))
rp0 = toy.make_toy(root)
Toy3.root = root; Toy3.region = json.loads(rp0.read_text())
spec = json.loads(sys.argv[1])
strokes = [fstroke(f"t{i:04d}", **kw) for i, kw in enumerate(spec, 1)]
rp = Toy3.pin.__func__(Toy3, "x", strokes)
real = C.verify
def spy(b0, b1, delta, **kw):
    v = real(b0, b1, delta, **kw)
    from compiler.verify import release as R
    r0, r1 = R.load_release(b0), R.load_release(b1)
    print("entries", [(e.law, len(e.selector.get("polygon_mm", []))) for e in delta.entries])
    for (p, o), a in r0.records.items():
        b = r1.records.get((p, o))
        if p == "features.arrow" and b is not None and a.digest() != b.digest():
            mv = L.Ctx(r0, r1).moved(o)
            print(o[:2], o[2][-12:], "changed", L._diff_fields(a, b), "moved", mv and mv["m"], "/", mv and mv["n"])
            if "assertions" in L._diff_fields(a, b):
                print("   a0", a.values["assertions"], "\n   a1", b.values["assertions"])
    print("verdict", v.status, [(x.code, x.owner[1:], x.field, x.detail[:200]) for x in v.violations][:10])
    return v
C.verify = spy
try:
    PR.compile_region(rp, root / "out_x", root); print("COMMITTED")
except OpsError as e:
    print("REFUSED", e.code)
