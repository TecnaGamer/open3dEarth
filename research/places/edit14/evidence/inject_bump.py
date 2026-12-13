"""EDIT-14 scratch: compile-region with a synthetic smooth bump injected at DTM level or field level (no compiler edits)."""
import os, sys
sys.path.insert(0, "/home/tecnagamer/Documents/open3dearth")
import numpy as np
mode = os.environ.get("E14_MODE", "none")
cx, cy, R, dz = [float(v) for v in os.environ.get("E14_BUMP", "0,0,20,1").split(",")]
def bump(X, Y):
    r = np.hypot(X - cx, Y - cy) / R
    return np.where(r < 1, dz * (0.5 + 0.5 * np.cos(np.pi * np.clip(r, 0, 1))), 0.0)
from compiler.real import sources, terrain, scene_osm, scene_no, scene, shore_surface
if mode == "dtm":
    def wrap(f):
        def g(*a, **k):
            d = f(*a, **k)
            ny, nx = d.z.shape
            X = d.x0 + (np.arange(nx) + 0.5) * d.res
            Y = d.y1 - (np.arange(ny) + 0.5) * d.res
            XX, YY = np.meshgrid(X, Y)
            d.z = d.z + bump(XX, YY)
            return d
        return g
    for m in (scene_osm, scene_no, scene): 
        if hasattr(m, "load_dtm"): m.load_dtm = wrap(m.load_dtm)
elif mode == "field":
    of = terrain.build_field
    def bf(*a, **k):
        f = of(*a, **k)
        ny, nx = f.z.shape
        XX, YY = np.meshgrid(f.x0 + np.arange(nx) * f.cell, f.y0 + np.arange(ny) * f.cell)
        f.z = f.z + bump(XX, YY)
        return f
    terrain.build_field = bf
    for m in (scene_osm, scene_no, scene): 
        if hasattr(m, "build_field"): m.build_field = bf
from compiler.cli import main
sys.exit(main(sys.argv[1:]))
