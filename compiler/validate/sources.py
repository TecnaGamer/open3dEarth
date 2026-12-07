"""Independent source reader (VAL-2). Reads the RAW region inputs (BGT GeoJSON, OSM Overpass JSON, NVDB JSON) without
any compiler adapter code (compiler/real/sources*.py, scene*.py are not imported) and returns plan geometry in the
DELIVERED release frame, so validators judge the release against the sources instead of against compiler stand-ins.

Binding: every raw file read is hashed and must equal the digest the release records for that input
(manifest.inputs[name].digest); otherwise the source comparison is NOT_CHECKED (the bytes on disk are not the bytes the
release was built from).

CRS (independent call path from compiler/real/geodesy.py, which uses a pinned PROJ pipeline): PROJ's EPSG-registered
operation chosen by pyproj.Transformer.from_crs(source, EPSG:4258) with the verified grid directories on the PROJ search
path (network disabled); the chosen operation is recorded. GEO-1 measured the pinned and registered paths
bit-identical (handoffs/GEO-1-2.md). OSM lat/lon is read as ETRS89 (HYPOTHESIS: Norwegian OSM geometry is largely
traced from EUREF89 sources; WGS 84 (G2139) differs from ETRS89 by ~0.8 m in 2026, ESTIMATE). Geodetic -> ECEF uses the
closed GRS80 formula here; ECEF -> ENU uses the release frame record (origin_q * Q, basis rows E, N, U). Plan positions
depend on the assumed ellipsoidal height only to second order (~h_err * d / R: 10 m -> 0.8 mm at 500 m); h = origin
height + the delivered surface z at the feature (two passes)."""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np
import shapely

from ..coordinates import Q

DATA_ROOT_ENV = "O3E_DATA_ROOT"
DEFAULT_DATA_ROOT = "/home/tecnagamer/open3dearth-data"
GRID_DIRS = ("cache/proj-data/nl_nsgi_rdtrans2018", "cache/proj-data/nl_nsgi_nlgeo2018",
             "cache/proj-data/no_kv_HREF2018B_NN2000_EUREF89")
# validator-side table of the raw files it reads (manifest input name -> relative path); independent of the region
# config's adapter wiring, bound to the release by digest
REGIONS = {
    "rotterdam_slice1": {"crs": "EPSG:28992", "bbox_key": "bbox_rd_mm", "files": {
        "bgt_wegdeel": "raw/bgt/rotterdam_slice1/wegdeel.geojson",
        "bgt_ondersteunendwegdeel": "raw/bgt/rotterdam_slice1/ondersteunendwegdeel.geojson",
        "bgt_pand": "raw/bgt/rotterdam_slice1/pand.geojson",
        "bgt_waterdeel": "raw/bgt/rotterdam_slice1/waterdeel.geojson",
        "bgt_overbruggingsdeel": "raw/bgt/rotterdam_slice1/overbruggingsdeel.geojson"}},
    "bergen_slice1": {"crs": "EPSG:25833", "bbox_key": "bbox_mm", "files": {
        "osm": "raw/osm/bergen_slice1/overpass.json",
        "nvdb_vegnett": "raw/nvdb/bergen_slice1/veglenkesekvenser_segmentert.json",
        "nvdb_bru": "raw/nvdb/bergen_slice1/vegobjekter_60_bru.json",
        "nvdb_tunnellop": "raw/nvdb/bergen_slice1/vegobjekter_67_tunnellop.json"}},
}
NVDB_Z_UNKNOWN = -999999.0     # NVDB vegnett WKT Z when the height is unknown (seen in the Bergen raw file)
GRS80_A = 6378137.0
GRS80_F = 1 / 298.257222101


class SourceUnavailable(RuntimeError):
    pass


def data_root():
    return Path(os.environ.get(DATA_ROOT_ENV, DEFAULT_DATA_ROOT))


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def bind_inputs(region: str, manifest_inputs: list, root=None) -> dict:
    """name -> Path of each raw file, verified against the release's recorded input digest."""
    if region not in REGIONS:
        raise SourceUnavailable(f"no independent source reader for region {region!r}")
    root = Path(root) if root else data_root()
    rec = {i.get("name"): i.get("digest") for i in manifest_inputs or []}
    out, bad = {}, []
    for name, rel in REGIONS[region]["files"].items():
        p = root / rel
        if name not in rec:
            bad.append(f"{name}: not an input of this release")
            continue
        if not p.is_file():
            bad.append(f"{name}: {p} missing")
            continue
        d = sha256(p)
        if d != rec[name]:
            bad.append(f"{name}: raw digest {d} != release input digest {rec[name]}")
            continue
        out[name] = p
    if bad:
        raise SourceUnavailable("; ".join(bad))
    return out


# ------------------------------------------------------------------ CRS: source -> ETRS89 geodetic -> ECEF -> ENU
def geodetic_to_ecef(lon_deg, lat_deg, h):
    lon, lat = np.radians(lon_deg), np.radians(lat_deg)
    e2 = GRS80_F * (2 - GRS80_F)
    N = GRS80_A / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    return np.stack([(N + h) * np.cos(lat) * np.cos(lon), (N + h) * np.cos(lat) * np.sin(lon),
                     (N * (1 - e2) + h) * np.sin(lat)], axis=-1)


def ecef_height(xyz):
    """Ellipsoidal height of an ECEF point (Bowring iteration, GRS80)."""
    x, y, z = xyz
    e2 = GRS80_F * (2 - GRS80_F)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1 - e2))
    for _ in range(8):
        N = GRS80_A / math.sqrt(1 - e2 * math.sin(lat) ** 2)
        h = p / math.cos(lat) - N
        lat = math.atan2(z, p * (1 - e2 * N / (N + h)))
    return h


class ToFrame:
    """Source CRS (or lon/lat ETRS89) -> release ENU metres."""

    def __init__(self, frame_record: dict, src_crs: str | None, root=None):
        self.origin = np.asarray(frame_record["origin_q"], np.float64) * Q
        self.basis = np.array([float.fromhex(h) for h in frame_record["basis_hex"]], np.float64).reshape(3, 3)
        self.h0 = ecef_height(self.origin)
        self.op = None
        self.t = None
        if src_crs:
            import pyproj
            pyproj.network.set_network_enabled(False)
            root = Path(root) if root else data_root()
            for d in GRID_DIRS:
                if (root / d).is_dir():
                    pyproj.datadir.append_data_dir(str(root / d))
            self.t = pyproj.Transformer.from_crs(src_crs, "EPSG:4258", always_xy=True)
            self.op = {"source_crs": src_crs, "target": "EPSG:4258", "operation": self.t.description,
                       "accuracy_m": self.t.accuracy, "proj": pyproj.proj_version_str}

    def lonlat(self, x, y):
        lon, lat = self.t.transform(np.asarray(x, float), np.asarray(y, float), errcheck=True)
        return np.asarray(lon, float), np.asarray(lat, float)

    def enu_from_lonlat(self, lon, lat, h_enu=0.0):
        e = geodetic_to_ecef(np.asarray(lon, float), np.asarray(lat, float), self.h0 + np.asarray(h_enu, float))
        return (e - self.origin) @ self.basis.T

    def enu(self, x, y, h_enu=0.0):
        lon, lat = self.lonlat(x, y)
        return self.enu_from_lonlat(lon, lat, h_enu)


def _poly_xy(coords_list, conv):
    """GeoJSON polygon rings -> shapely Polygon via conv((k,2)) -> (k,2)."""
    rings = [conv(np.asarray(r, float)[:, :2]) for r in coords_list if len(r) >= 4]
    if not rings:
        return shapely.Polygon()
    return shapely.make_valid(shapely.Polygon(rings[0], rings[1:]))


def transform_geoms(geoms_src, conv_xy_h, z_lookup=None):
    """Two-pass plan transform: pass 1 at h = origin height; pass 2 at h = delivered z at the feature (if z_lookup)."""
    out = [shapely.transform(g, lambda a: conv_xy_h(a, 0.0)) for g in geoms_src]
    if z_lookup is None:
        return out
    pts = np.array([[g.representative_point().x, g.representative_point().y] if not g.is_empty else [0.0, 0.0]
                    for g in out]) if out else np.zeros((0, 2))
    z = z_lookup(pts) if len(pts) else np.zeros(0)
    return [shapely.transform(g, lambda a, zz=zz: conv_xy_h(a, zz)) for g, zz in zip(geoms_src, z)]


# ------------------------------------------------------------------ readers (plain JSON; semantic rules declared here)
def read_bgt(path: Path) -> list:
    """Current BGT records only: eind_registratie and termination_date null (superseded versions excluded)."""
    d = json.loads(path.read_bytes())
    out = []
    for ft in d.get("features", []):
        pr = ft.get("properties", {}) or {}
        g = ft.get("geometry")
        if not g:
            continue
        rec = {"key": pr.get("lokaal_id"), "level": pr.get("relatieve_hoogteligging"), "props": pr,
               "current": pr.get("eind_registratie") is None and pr.get("termination_date") is None,
               "geom_type": g["type"], "coords": g["coordinates"]}
        out.append(rec)
    return out


def bgt_polygon_src(rec):
    """Polygon in SOURCE coordinates (RD metres)."""
    if rec["geom_type"] == "Polygon":
        return shapely.make_valid(shapely.Polygon(np.asarray(rec["coords"][0], float)[:, :2],
                                                  [np.asarray(r, float)[:, :2] for r in rec["coords"][1:]]))
    if rec["geom_type"] == "MultiPolygon":
        return shapely.make_valid(shapely.MultiPolygon([
            shapely.Polygon(np.asarray(p[0], float)[:, :2], [np.asarray(r, float)[:, :2] for r in p[1:]])
            for p in rec["coords"]]))
    return shapely.Polygon()


def read_osm(path: Path) -> list:
    return json.loads(path.read_bytes()).get("elements", [])


def _ll(geom):
    return np.array([[p["lon"], p["lat"]] for p in geom if p], float)


def osm_area_lonlat(el):
    """Closed way or multipolygon relation -> Polygon in lon/lat (None if not an area)."""
    if el["type"] == "way":
        g = _ll(el.get("geometry", []))
        if len(g) >= 4 and np.allclose(g[0], g[-1]):
            return shapely.make_valid(shapely.Polygon(g))
        return None
    if el["type"] == "relation" and (el.get("tags", {}).get("type") == "multipolygon"):
        outer = [shapely.LineString(_ll(m["geometry"])) for m in el.get("members", [])
                 if m.get("type") == "way" and m.get("role") in ("outer", "") and len(m.get("geometry", [])) >= 2]
        inner = [shapely.LineString(_ll(m["geometry"])) for m in el.get("members", [])
                 if m.get("type") == "way" and m.get("role") == "inner" and len(m.get("geometry", [])) >= 2]
        po = shapely.union_all(list(shapely.get_parts(shapely.polygonize(outer)))) if outer else shapely.Polygon()
        pi = shapely.union_all(list(shapely.get_parts(shapely.polygonize(inner)))) if inner else shapely.Polygon()
        g = po.difference(pi) if not pi.is_empty else po
        return g if not g.is_empty else None
    return None


def read_nvdb(path: Path) -> list:
    return json.loads(path.read_bytes()).get("objekter", [])


def nvdb_props(o):
    return {e.get("navn"): e.get("verdi") for e in o.get("egenskaper", [])}


def wkt_xy(wkt: str):
    g = shapely.from_wkt(wkt)
    return shapely.force_2d(g)


def bbox_polygon_enu(to: ToFrame, bbox_mm, n=200):
    """The declared region box (source CRS, mm) densified and transformed into the frame."""
    x0, y0, x1, y1 = (v / 1000.0 for v in bbox_mm)
    t = np.linspace(0, 1, n, endpoint=False)
    ring = np.concatenate([np.column_stack([x0 + (x1 - x0) * t, np.full(n, y0)]),
                           np.column_stack([np.full(n, x1), y0 + (y1 - y0) * t]),
                           np.column_stack([x1 - (x1 - x0) * t, np.full(n, y1)]),
                           np.column_stack([np.full(n, x0), y1 - (y1 - y0) * t])])
    e = to.enu(ring[:, 0], ring[:, 1])
    return shapely.Polygon(e[:, :2]), (x0, y0, x1, y1)
