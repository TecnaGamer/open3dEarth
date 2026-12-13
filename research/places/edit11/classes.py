import sys,json,collections
from pathlib import Path
from compiler import product_formats as pf

out=Path(sys.argv[1])
from compiler.ops.api import *
import compiler.real.sources
from compiler.build import current_release
rel=current_release(out)
print(rel)
recs=pf.read_features_arrow((rel/"features.arrow").read_bytes())["features"]
c=collections.defaultdict(list)
for r in recs: c[(r["class"],r["kind"])].append(r)
for k,v in sorted(c.items()):
    r=v[0]; print(k,len(v),r["external_keys"][:2],[a for a,_ in r["attributes"]][:14], dict(r["attributes"]).get("material"))
