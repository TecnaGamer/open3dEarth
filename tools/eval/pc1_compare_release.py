"""PC-1 validation only: compare fitted deck heights with the deck heights of an existing Rotterdam release.
Decodes release vertices ECEF -> ETRS89 (pyproj EPSG:4978 -> 4937) -> RD (pyproj default, the M1-a forward path) and
NAP = h - 43.0 m (the M1-a constant geoid offset, ESTIMATE). This inverse exists only to read the OLD release for
comparison; it is not a production datum transform (GEO-1 owns geodesy.py).
Usage: <venv python> -I -B tools/eval/pc1_compare_release.py <release_dir> <deck_fits.json> <out.json>"""
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from compiler.real import pointcloud as pc  # noqa: E402

Q = 2.0 ** -17
OFFSET_M1A = 43.0


def main(rel, fits_path, out):
    from pyproj import Transformer
    t1 = Transformer.from_crs("EPSG:4978", "EPSG:4937", always_xy=True)
    t2 = Transformer.from_crs("EPSG:4258", "EPSG:28992", always_xy=True)
    from compiler import product_formats                 # features.arrow (v2) or legacy features.json
    feats = product_formats.read_feature_records(rel)
    fits = pc.load_observations(fits_path)
    owner = {}
    for f in fits:
        for m in f.members:
            owner[(m["source_id"], m["key"])] = f
    res = {}
    plateau_check = []
    for ft in feats:
        keys = [tuple(k) for k in ft["external_keys"]]
        f = next((owner[k] for k in keys if k in owner), None)
        if ft["class"] not in ("deck_surface", "bridge_structure") and f is None:
            continue
        if not ft.get("triangles"):
            continue
        q = np.asarray(ft["positions_q"], np.int64).reshape(-1, 3) * Q
        lon, lat, h = t1.transform(q[:, 0], q[:, 1], q[:, 2])
        x, y = t2.transform(lon, lat)
        z = np.asarray(h) - OFFSET_M1A
        attrs = dict(ft.get("attributes", []))
        if "deck_plateau_mm" in attrs:
            plateau_check.append((attrs["deck_plateau_mm"], round(float(z.max()), 3)))
        # top surface only: max z per 1 cm xy (bridge_structure also carries an underside)
        key = np.rint(np.column_stack([x, y]) * 100).astype(np.int64)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        zt = np.full(inv.max() + 1, -1e9)
        np.maximum.at(zt, inv.ravel(), z)
        top = z >= zt[inv.ravel()] - 1e-6
        rec = res.setdefault(ft["external_keys"][0][1] + "|" + ft["class"],
                             {"class": ft["class"], "keys": keys, "group": f.group_id if f else None,
                              "level": attrs.get("bgt_level"), "z_compiler_mm": [], "z_fit_mm": [], "code": []})
        if f is None:
            continue
        zf, code = f.z_at(np.asarray(x)[top], np.asarray(y)[top])
        rec["z_compiler_mm"] += np.rint(z[top] * 1000).astype(int).tolist()
        rec["z_fit_mm"] += [None if not np.isfinite(v) else int(round(v * 1000)) for v in zf]
        rec["code"] += code.tolist()
    rows = []
    for k in sorted(res):
        r = res[k]
        zc = np.asarray(r["z_compiler_mm"], float) / 1000
        zf = np.asarray([np.nan if v is None else v for v in r["z_fit_mm"]], float) / 1000
        ok = np.isfinite(zf)
        row = {"feature": k, "group": r["group"], "level": r["level"], "n_vertices": int(len(zc)),
               "n_with_fit": int(ok.sum()),
               "compiler_z_range_m": [round(float(zc.min()), 3), round(float(zc.max()), 3)] if len(zc) else None}
        if ok.any():
            d = zc[ok] - zf[ok]
            row.update({"fit_z_range_m": [round(float(zf[ok].min()), 3), round(float(zf[ok].max()), 3)],
                        "dz_compiler_minus_fit_median_m": round(float(np.median(d)), 3),
                        "dz_p05_p95_m": [round(float(np.quantile(d, 0.05)), 3), round(float(np.quantile(d, 0.95)), 3)],
                        "dz_max_abs_m": round(float(np.abs(d).max()), 3)})
        rows.append(row)
    doc = {"release": str(rel), "fits": str(fits_path), "decode": "ECEF->4937->28992, NAP=h-43.0 (M1-a constant)",
           "plateau_check_mm_vs_decoded_max_m": plateau_check[:20], "rows": rows}
    Path(out).write_text(json.dumps(doc, indent=1, sort_keys=True))
    for r in rows:
        print(json.dumps(r))


if __name__ == "__main__":
    main(*sys.argv[1:4])
