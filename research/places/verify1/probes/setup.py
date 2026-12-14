import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("PROBE_WORK", os.path.join(HERE, "work"))      # fixtures are built by setup.py under here (gitignored), not /tmp
"""build toy b0 / b1 once into /tmp/v4r/fx (reviewer fixture)"""
import json, sys, glob
from pathlib import Path
sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth")
from compiler.ops import toy
from compiler.real import pipeline_real as PR
from compiler.tests.test_terrain3 import Toy3
from compiler.tests.test_terrain1 import fstroke
root = Path(ROOT + "/fx"); root.mkdir(parents=True, exist_ok=True)
rp = toy.make_toy(root)
region = json.loads(rp.read_text())
Toy3.root = root; Toy3.region = region
PR.compile_region(rp, root / "out_b0", root)
PR.compile_region(Toy3.pin.__func__(Toy3, "bump", [fstroke()]), root / "out_b1", root)
print(sorted(glob.glob(str(root / "out_b*/releases/*"))))
