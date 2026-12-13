import json, sys
import numpy as np, shapely
from compiler.real import buildings_detail as BD
def rect(w,h,ang=0):
    g=shapely.box(0,0,w,h); return shapely.affinity.rotate(g,ang,origin=(0,0))
cases=[]
for shape in ("hipped","gabled","pyramidal","skillion"):
    for (w,h,ang) in ((10,10,0),(12,11.8,0),(15,10,0),(12.3,12.0,17),(20,8,31),(9,9.2,0)):
        cases.append((shape,w,h,ang))
out=[]
for shape,w,h,ang in cases:
    g=rect(w,h,ang)
    m=BD.osm_roof_model(g,{"roof:shape":shape},3.0,3.0+2.0)
    if m is None: out.append({"case":[shape,w,h,ang],"model":None}); continue
    out.append({"case":[shape,w,h,ang],"model":{"faces":[[repr(f.fid),[repr(tuple(map(float,c))) for c in (f.poly.exterior.coords if f.poly is not None else [])],[repr(float(x)) for x in np.ravel(f.plane)]] for f in m.faces],
      "lines":[[repr(tuple(map(float,c))) for c in l.coords] for l in m.lines],"attrs":{k:repr(v) for k,v in sorted(m.attrs.items())}}})
json.dump(out,open(sys.argv[1],"w"),indent=0,sort_keys=True)
print(len(out), sum(1 for o in out if o["model"]))
