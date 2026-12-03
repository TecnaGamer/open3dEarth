"""GEO-1 A/B: effect of replacing the ESTIMATED transformation (Helmert (8) / inverse UTM + constant geoid offset 43 m /
47 m) by the official grid transformation, measured on the real scene geometry of one region.

Builds the scene ONCE (current code), converts the same native vertices with the OLD formula (re-implemented here only
for this measurement) and with geodesy.Converter, expresses each in its own region frame (as the compiler does), and
reports per-vertex shifts and the change of every declared crossing's vertical separation proxy.
Run: nice -n 19 $PY -I -B tools/geodesy/ab_scene_shift.py compiler/real/regions/<region>.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np            # noqa: E402
import pyproj                 # noqa: E402

from compiler.coordinates import frame_from_geodetic, quantize_ecef   # noqa: E402
from compiler.real import pipeline_real as P                        # noqa: E402
from compiler.real import scene, scene_no                           # noqa: E402

pyproj.network.set_network_enabled(False)
OLD_CONST = {"nl": 43.0, "no": 47.0}
HELM8 = ("+step +proj=push +v_3 +step +proj=cart +ellps=bessel +step +proj=helmert +x=565.7381 +y=50.4018 "
         "+z=465.2904 +rx=0.395025981036064 +ry=-0.330772431242031 +rz=1.87607329462821 +s=4.07244 "
         "+convention=coordinate_frame +step +inv +proj=cart +ellps=GRS80 +step +proj=pop +v_3")
STEREA = ("+step +inv +proj=sterea +lat_0=52.1561605555556 +lon_0=5.38763888888889 +k=0.9999079 +x_0=155000 "
          "+y_0=463000 +ellps=bessel")


class OldConverter:
    def __init__(self, region):
        self.prof = P.profile(region)
        if self.prof == "nl":
            pipe = f"+proj=pipeline {STEREA} {HELM8} +step +proj=unitconvert +xy_in=rad +xy_out=deg"
        else:
            pipe = (f"+proj=pipeline +step +inv +proj=utm +zone={int(region['crs_epsg']) - 25800} +ellps=GRS80 "
                    "+step +proj=unitconvert +xy_in=rad +xy_out=deg")
        self.t = pyproj.Transformer.from_pipeline(pipe)
        self.g = pyproj.Transformer.from_crs("EPSG:4937", "EPSG:4936", always_xy=True)
        self.c = OLD_CONST[self.prof]

    def geodetic(self, x, y):
        x = np.asarray(x, np.float64)
        lon, lat = self.t.transform(x, np.asarray(y, np.float64), np.zeros_like(x))[:2]
        return np.asarray(lat), np.asarray(lon)

    def to_ecef_q(self, a):
        lat, lon = self.geodetic(a[:, 0], a[:, 1])
        X, Y, Z = self.g.transform(lon, lat, a[:, 2] + self.c)
        return quantize_ecef(np.stack([X, Y, Z], axis=1))

    def frame(self, cx, cy, h=0.0):
        lat, lon = self.geodetic([cx], [cy])
        return frame_from_geodetic(float(lat[0]), float(lon[0]), h + self.c)


def main(region_path):
    region = P.load_region(region_path)
    builder = scene_no.NorwaySceneBuilder if P.profile(region) == "no" else scene.SceneBuilder
    feats, rels, report = builder(region, P.DEFAULT_DATA_ROOT).run()
    allv = np.concatenate([f.verts for f in feats])
    res = {"region": region["name"], "features": len(feats), "vertices": int(len(allv)), "relations": len(rels)}
    loc = {}
    for name, conv in (("old", OldConverter(region)), ("new", P.make_converter(region))):
        fr = P.region_frame(region, conv)
        loc[name] = fr.ecef_q_to_local(conv.to_ecef_q(allv))
        res[f"{name}_frame_origin_q"] = list(fr.origin_q)
    d = loc["new"] - loc["old"]
    res["shift_local_E_m"] = [float(d[:, 0].min()), float(d[:, 0].max())]
    res["shift_local_N_m"] = [float(d[:, 1].min()), float(d[:, 1].max())]
    res["shift_local_U_m"] = [float(d[:, 2].min()), float(d[:, 2].max())]
    oq = np.array(res["new_frame_origin_q"], np.float64) - np.array(res["old_frame_origin_q"], np.float64)
    res["frame_origin_move_m"] = float(np.linalg.norm(oq) * 2.0 ** -17)
    # absolute shift (ECEF) of every vertex: |new - old| in metres
    eo = OldConverter(region).to_ecef_q(allv).astype(np.float64)
    en = P.make_converter(region).to_ecef_q(allv).astype(np.float64)
    ab = np.linalg.norm(en - eo, axis=1) * 2.0 ** -17
    res["absolute_ecef_shift_m"] = [float(ab.min()), float(ab.max()), float(ab.mean())]
    # crossings: change of the over-minus-under vertical separation, bounded by the extreme per-feature U shifts
    off, idx = 0, {}
    for f in feats:
        idx[(f.source_id, f.key)] = (off, off + len(f.verts))
        off += len(f.verts)
    worst, n = 0.0, 0
    decks = []
    for r in rels:
        if tuple(r.over) not in idx or tuple(r.under) not in idx:
            continue
        a, b = idx[tuple(r.over)], idx[tuple(r.under)]
        du_o, du_u = d[a[0]:a[1], 2], d[b[0]:b[1], 2]
        if not len(du_o) or not len(du_u):
            continue
        bound = max(abs(float(du_o.max() - du_u.min())), abs(float(du_o.min() - du_u.max())))
        worst = max(worst, bound)
        n += 1
        decks.append(bound)
    res["crossings_measured"] = n
    res["crossing_separation_change_bound_m"] = {"max": worst, "median": float(np.median(decks)) if decks else 0.0}
    print(json.dumps(res, indent=1, sort_keys=True))


if __name__ == "__main__":
    main(sys.argv[1])
