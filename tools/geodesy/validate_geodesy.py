"""GEO-1 validation of compiler/real/geodesy.py (offline; reads only the pinned grids). Prints one JSON document.

Checks (each records expected vs obtained):
  A  pinned pipeline == PROJ's EPSG-registered operation (bit-level) at slice points
  B  NL horizontal: RDNAPTRANS2018 hybrid (rdtrans2018) vs variant 1 (rdcorr2018 + 7-parameter similarity), NL-wide
  C  vertical: PROJ vgridshift vs an independent numpy bilinear interpolation of the same grid files
  D  NO horizontal: PROJ inverse UTM vs an independent Krueger n^6 series implementation (and PROJ evenden_snyder)
  E  round trip national -> ETRS89 -> national
  F  definitional control: RD origin (EPSG:28992 natural origin) and old-vs-new differences per region
Run: nice -n 19 $PY -I -B tools/geodesy/validate_geodesy.py  (repo root is put on sys.path explicitly)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np            # noqa: E402
import pyproj                 # noqa: E402
import rasterio               # noqa: E402

from compiler.real import geodesy as G   # noqa: E402

pyproj.network.set_network_enabled(False)
R = 6371000.0
SLICES = {"nl-rdnap2018": ("EPSG:7415", (92300.0, 435400.0, 93300.0, 436400.0), 43.0),
          "no-utm33-nn2000": ("EPSG:5973", (-31670.0, 6733100.0, -30670.0, 6734100.0), 47.0)}

HELM8 = ("+step +proj=push +v_3 +step +proj=cart +ellps=bessel +step +proj=helmert +x=565.7381 +y=50.4018 "
        "+z=465.2904 +rx=0.395025981036064 +ry=-0.330772431242031 +rz=1.87607329462821 +s=4.07244 "
        "+convention=coordinate_frame +step +inv +proj=cart +ellps=GRS80 +step +proj=pop +v_3")
STEREA = ("+step +inv +proj=sterea +lat_0=52.1561605555556 +lon_0=5.38763888888889 +k=0.9999079 +x_0=155000 "
      "+y_0=463000 +ellps=bessel")


def grid_pts(bb, n=21):
    xs, ys = np.meshgrid(np.linspace(bb[0], bb[2], n), np.linspace(bb[1], bb[3], n))
    return xs.ravel(), ys.ravel()


def dist_m(lat1, lon1, lat2, lon2):
    dy = np.radians(lat2 - lat1) * R
    dx = np.radians(lon2 - lon1) * R * np.cos(np.radians(lat1))
    return np.hypot(dx, dy)


def bilinear_grid(path, lat, lon):
    """Independent bilinear interpolation of a PixelIsPoint geographic grid (band 1)."""
    with rasterio.open(path) as d:
        a = d.read(1).astype(np.float64)
        t = d.transform
    # PixelIsPoint: GDAL exposes the area convention, node centres at +0.5 pixel
    fx = (lon - t.c) / t.a - 0.5
    fy = (lat - t.f) / t.e - 0.5
    i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - i, fy - j
    return ((a[j, i] * (1 - tx) + a[j, i + 1] * tx) * (1 - ty) + (a[j + 1, i] * (1 - tx) + a[j + 1, i + 1] * tx) * ty)


def krueger_inverse_utm(E, N, zone, a=6378137.0, f=1 / 298.257222101, k0=0.9996):
    n = f / (2 - f)
    A = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64 + n ** 6 / 256)
    beta = [n / 2 - 2 * n ** 2 / 3 + 37 * n ** 3 / 96 - n ** 4 / 360 - 81 * n ** 5 / 512 + 96199 * n ** 6 / 604800,
            n ** 2 / 48 + n ** 3 / 15 - 437 * n ** 4 / 1440 + 46 * n ** 5 / 105 + 1118711 * n ** 6 / 3870720,
            17 * n ** 3 / 480 - 37 * n ** 4 / 840 - 209 * n ** 5 / 4480 + 5569 * n ** 6 / 90720,
            4397 * n ** 4 / 161280 - 11 * n ** 5 / 504 - 830251 * n ** 6 / 7257600,
            4583 * n ** 5 / 161280 - 108847 * n ** 6 / 3991680,
            20648693 * n ** 6 / 638668800]
    delta = [2 * n - 2 * n ** 2 / 3 - 2 * n ** 3 + 116 * n ** 4 / 45 + 26 * n ** 5 / 45 - 2854 * n ** 6 / 675,
             7 * n ** 2 / 3 - 8 * n ** 3 / 5 - 227 * n ** 4 / 45 + 2704 * n ** 5 / 315 + 2323 * n ** 6 / 945,
             56 * n ** 3 / 15 - 136 * n ** 4 / 35 - 1262 * n ** 5 / 105 + 73814 * n ** 6 / 2835,
             4279 * n ** 4 / 630 - 332 * n ** 5 / 35 - 399572 * n ** 6 / 14175,
             4174 * n ** 5 / 315 - 144838 * n ** 6 / 6237,
             601676 * n ** 6 / 22275]
    xi = (np.asarray(N) - 0.0) / (k0 * A)
    eta = (np.asarray(E) - 500000.0) / (k0 * A)
    xp, ep = xi.copy(), eta.copy()
    for j, b in enumerate(beta, 1):
        xp -= b * np.sin(2 * j * xi) * np.cosh(2 * j * eta)
        ep -= b * np.cos(2 * j * xi) * np.sinh(2 * j * eta)
    chi = np.arcsin(np.sin(xp) / np.cosh(ep))
    lam = math.radians(zone * 6 - 183) + np.arctan2(np.sinh(ep), np.cos(xp))
    phi = chi.copy()
    for j, d in enumerate(delta, 1):
        phi += d * np.sin(2 * j * chi)
    return np.degrees(phi), np.degrees(lam)


def main():
    out = {"proj": pyproj.proj_version_str, "pyproj": pyproj.__version__}
    gd = G.grid_dir()
    for g in G.GRIDS:
        pyproj.datadir.append_data_dir(str(gd / Path(g).stem))
    # A + C + E + F per region
    for pid, (src, bb, old_const) in SLICES.items():
        c = G.Converter(pid)
        x, y = grid_pts(bb)
        H = np.full_like(x, 10.0)
        lat, lon, h = c.geodetic3(x, y, H)
        grp = pyproj.transformer.TransformerGroup(src, "EPSG:4937", always_xy=True)
        tr = grp.transformers[0]
        lo2, la2, h2 = tr.transform(x, y, H)
        r = {"A_epsg_operation": tr.description, "A_epsg_accuracy_m": tr.accuracy,
             "A_matches_profile": tr.description.startswith(c.profile.epsg_operation),
             "A_max_horizontal_diff_m": float(dist_m(lat, lon, la2, lo2).max()),
             "A_max_vertical_diff_m": float(np.abs(h2 - h).max())}
        gname = [g for g in c.profile.grids if "geo" in g or "HREF" in g][0]
        N_indep = bilinear_grid(G.grid_path(gname), lat, lon)
        r["C_N_proj_range_m"] = [float((h - H).min()), float((h - H).max())]
        r["C_max_abs_diff_proj_vs_numpy_bilinear_m"] = float(np.abs((h - H) - N_indep).max())
        xb, yb, Hb = c._t.transform(lon, lat, h, direction="INVERSE")
        r["E_roundtrip_max_horizontal_m"] = float(np.hypot(xb - x, yb - y).max())
        r["E_roundtrip_max_vertical_m"] = float(np.abs(Hb - H).max())
        # geoid gradient (relative distortion inside the slice)
        n = int(math.isqrt(len(x)))
        Ng = (h - H).reshape(n, n)
        step = (bb[2] - bb[0]) / (n - 1)
        gy, gx = np.gradient(Ng, step)
        r["N_max_gradient_mm_per_m"] = float(np.hypot(gx, gy).max() * 1000)
        r["F_old_constant_m"] = old_const
        r["F_vertical_shift_new_minus_old_m"] = [float((h - H - old_const).min()), float((h - H - old_const).max())]
        if pid.startswith("nl"):
            # old path = "Amersfoort to ETRS89 (8)" (7-parameter, EPSG accuracy 0.25 m), pinned explicitly because the
            # grid dirs are on the search path here and from_crs would now select (9)
            old = pyproj.Transformer.from_pipeline(f"+proj=pipeline {STEREA} {HELM8} "
                                                   "+step +proj=unitconvert +xy_in=rad +xy_out=deg")
            olo, ola = old.transform(x, y, np.zeros_like(x))[:2]
            d = dist_m(lat, lon, ola, olo)
            r["F_old_horizontal_operation"] = old.description
            r["F_horizontal_shift_new_vs_old_m"] = [float(d.min()), float(d.max()), float(d.mean())]
        else:
            r["F_horizontal_shift_new_vs_old_m"] = [0.0, 0.0, 0.0]
            kla, klo = krueger_inverse_utm(x, y, 33)
            r["D_max_diff_proj_vs_krueger_n6_m"] = float(dist_m(lat, lon, kla, klo).max())
            es = pyproj.Transformer.from_pipeline("+proj=pipeline +step +inv +proj=utm +zone=33 +ellps=GRS80 "
                                                  "+algo=evenden_snyder +step +proj=unitconvert +xy_in=rad +xy_out=deg")
            elo, ela = es.transform(x, y)
            r["D_max_diff_proj_default_vs_evenden_snyder_m"] = float(dist_m(lat, lon, ela, elo).max())
        r["step"] = c.step
        out[pid] = r
    # B: NL-wide hybrid vs variant 1 (rdcorr2018 + Amersfoort to ETRS89 (8) 7-parameter similarity, fixed h=0)
    rdcorr = gd / "nl_nsgi_rdcorr2018" / "nl_nsgi_rdcorr2018.tif"
    if rdcorr.is_file():
        res = {}
        for sign in ("", "+inv "):
            v1 = pyproj.Transformer.from_pipeline(f"+proj=pipeline {STEREA} +step {sign}+proj=hgridshift +grids={rdcorr} "
                                                  f"{HELM8} +step +proj=unitconvert +xy_in=rad +xy_out=deg")
            hy = G.Converter("nl-rdnap2018")
            xs, ys = np.meshgrid(np.arange(15000.0, 275001.0, 5000.0), np.arange(310000.0, 615001.0, 5000.0))
            xs, ys = xs.ravel(), ys.ravel()
            la, lo, _ = hy.geodetic3(xs, ys, np.zeros_like(xs))
            vlo, vla = v1.transform(xs, ys, np.zeros_like(xs))[:2]
            dd = dist_m(la, lo, vla, vlo)
            sl = (xs >= 90000) & (xs <= 95000) & (ys >= 435000) & (ys <= 440000)
            res["inverse_grid" if sign else "forward_grid"] = {"n": int(len(xs)), "max_m": float(dd.max()),
                                                                "p99_m": float(np.percentile(dd, 99)),
                                                                "slice_cell_max_m": float(dd[sl].max())}
        out["B_nl_hybrid_vs_variant1"] = res
    # F: definitional control: RD natural origin (EPSG:28992) -> Amersfoort geographic
    t = pyproj.Transformer.from_crs("EPSG:28992", "EPSG:4289", always_xy=True)
    lo, la = t.transform(155000.0, 463000.0)
    exp_lat = 52 + 9 / 60 + 22.178 / 3600
    exp_lon = 5 + 23 / 60 + 15.500 / 3600
    out["F_rd_origin"] = {"expected_deg": [exp_lat, exp_lon], "obtained_deg": [la, lo],
                          "diff_m": float(dist_m(np.array(exp_lat), np.array(exp_lon), np.array(la), np.array(lo)))}
    print(json.dumps(out, indent=1, sort_keys=True))


if __name__ == "__main__":
    main()
