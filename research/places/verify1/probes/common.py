import os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.environ.get("PROBE_WORK", os.path.join(HERE, "work"))      # fixtures are built by setup.py under here (gitignored), not /tmp
import json, sys, glob, copy
from pathlib import Path
sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth")
from compiler import canon
from compiler.verify import compare as C, delta as D, release as R, mutations as M, laws as L
B0 = Path(sorted(glob.glob(ROOT + "/fx/out_b0/releases/*"))[0])
B1 = Path(sorted(glob.glob(ROOT + "/fx/out_b1/releases/*"))[0])
def out(name, v):
    print(f"{name}: {v.status} changed={v.stats.get('changed')} covered={v.stats.get('covered_changed')} viol={[ (x.code,x.product,x.field) for x in v.violations[:4]]}")
