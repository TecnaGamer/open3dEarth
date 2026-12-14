import json, sys
sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth")
from compiler.ops import toy, sculpt as SC
from compiler.tests.test_terrain1 import fstroke, layer_bytes
from compiler.real import pipeline_real as PR
from compiler.verify import delta as D
import tempfile
from pathlib import Path
root = Path(tempfile.mkdtemp(dir="/tmp", prefix="mp-"))
region = json.loads(toy.make_toy(root).read_text())
conv = PR.make_converter(region); frame = PR.region_frame(region, conv)
for n in (7, 8):
    strokes = [fstroke(f"t{i:04d}", path=[[400020000 + 35000 * i, 4400250000]], radius_mm=3000) for i in range(n)]
    raw = layer_bytes(strokes)
    try:
        d = SC.SculptProducer().declare(raw, {"conv": conv, "frame": frame}, region["params"])
        print(n, "strokes ->", len(d.entries), "entries OK")
    except Exception as e:
        print(n, "strokes ->", type(e).__module__, type(e).__name__, str(e)[:160])
