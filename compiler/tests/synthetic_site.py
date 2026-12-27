"""A small synthetic format-2 site, written only by the repository's own writers. Test data, not a real place.

  release products   compiler.product_formats, compiler.real.products_real (helpers of test_demo2 and test_demo10)
  adapter level      compiler/instr/facade_dump.py --continue build ... (facade generator, roads, roof elements)
  one chunk          compiler.web.chunks.convert, facade_objects
  site               compiler.web.stream.stitch_streamed(instr_format=2)

make(out) writes the site to `out` and returns its truth: per building the footprint, heights and triangles that went into
the writers, in level metres of the site frame. The truth is never written into the site.

Stand-ins: a constant undulation instead of the GEOID18 grid, flat test textures, a dummy three.js, an empty denylist, one
invented roof colour (real ones come from imagery and are refused in a published site: scan.REFUSED_SECTIONS).
The external keys are invented: a way with such a number may exist in OpenStreetMap, but nothing here is taken from it.

Run: <venv python> -B -m compiler.tests.synthetic_site OUT [--truth FILE] [--synthetic-ids] [--no-elements] [--chunk-frame]
OUT must not exist, and its parent folder is locked while the site is written. About 15 s, needs node.
"""
import argparse
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO), str(REPO / "compiler" / "adapters")]

from compiler import product_formats as pf  # noqa: E402
from compiler.real import geodesy as G, products_real  # noqa: E402
from compiler.tests import test_demo2 as T2, test_demo10 as T10, test_tex1 as TX  # noqa: E402

AREA = "synthetic"
REGION = REPO / "compiler/real/regions/fellspoint_place3_cv9r.json"
UNDULATION_M = -32.78650399772462       # GEOID18 at the centre of REGION, so the frame is the one the real site has
TURN = math.radians(2.9)                # nothing in a real place is axis aligned
OSM = "org.osm.overpass"
FIRST_ID = 900000001
ROOF_NZ = 0.7                           # facade.py: steeper roofs belong to the facade record, the others to GEO2
ROOF = "o3e_v_facade_generic_roof"
TINT = [25, 20, 18, 80]                 # colour fact of the building "tint": [q, q, q, area m2]
ATTIC = dict(x0=56., x1=63., back=-26., mid=-19., front=-12., deck=9., pitch=30.)


@contextmanager
def flat_geoid():
    """geodesy.Converter without the GEOID18 file: the same pinned pipeline, one undulation for the whole region."""
    class Flat(G.Converter):
        def __init__(self, region):
            import pyproj
            self.profile = pr = G.PROFILES[G.profile_for_region(region)]
            step = "+step +proj=vgridshift +grids={us_noaa_g2018u0.tif} +multiplier=1 "
            if step not in pr.pipeline:
                raise ValueError("unexpected conversion pipeline")
            self._t = pyproj.Transformer.from_pipeline(pr.pipeline.replace(step, ""))
            self._g = pyproj.Transformer.from_crs(pr.geographic3d, pr.geocentric, always_xy=True)

        def geodetic3(self, x, y, h):
            lat, lon, he = super().geodetic3(x, y, h)
            return lat, lon, he + UNDULATION_M

    with mock.patch.object(G, "converter_for_region", lambda region, root=None: Flat(region)):
        yield


# ---- the place -----------------------------------------------------------------------------------------------------------
def ground(x, y):
    return 3.0 + 0.012 * x + 0.35 * np.sin(x / 70.0) - 0.006 * y


def turn(P):
    P = np.array(P, np.float64)
    c, s = math.cos(TURN), math.sin(TURN)
    P[..., :2] = P[..., :2] @ np.array([[c, s], [-s, c]])
    return P


def sheet(x0, x1, y0, y1, dz, step=2.0):
    P, T = T2._grid(x0, x1, y0, y1, 0.0, step)
    P[:, 2] = ground(P[:, 0], P[:, 1]) + dz
    return turn(P), T


def rect(x0, x1, y0, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def prism(ring, height):
    """Counterclockwise footprint, flat roof, walls down to the lowest ground."""
    import shapely
    r = np.asarray(ring, np.float64)
    lo = float(ground(r[:, 0], r[:, 1]).min())
    hi = lo + height
    parts = [T10._quads([[(*a, lo), (*b, lo), (*b, hi), (*a, hi)] for a, b in zip(r, np.roll(r, -1, axis=0))])]
    for t in shapely.constrained_delaunay_triangles(shapely.Polygon(r)).geoms:
        c = np.asarray(shapely.geometry.polygon.orient(t).exterior.coords)[:3, :2]
        parts.append(T10._polys([[(*p, hi) for p in c]]))
    P, T = T10._merge(parts)
    return turn(P), T


def on_ground(P, T):
    P = P.copy()
    P[:, 2] += float(ground(P[:, 0], P[:, 1]).min()) - T10.Z0
    return turn(P), T


def attic_heights():
    a = ATTIC
    base = float(ground(np.array([a["x0"], a["x0"]]), np.array([a["back"], a["front"]])).min())
    deck = base + a["deck"]
    return base, deck, deck - (a["mid"] - a["back"]) * math.tan(math.radians(a["pitch"]))


def attic():
    """Flat deck in front, a 30 degree slope behind. Carries the parapet, the chimney and the dormer."""
    a = ATTIC
    x0, x1, yb, ym, yf = (a[k] for k in ("x0", "x1", "back", "mid", "front"))
    z, d, e = attic_heights()
    P, T = T10._polys([
        [(x1, yf, z), (x0, yf, z), (x0, yf, d), (x1, yf, d)],
        [(x0, yb, z), (x1, yb, z), (x1, yb, e), (x0, yb, e)],
        [(x1, yb, z), (x1, yf, z), (x1, yf, d), (x1, ym, d), (x1, yb, e)],
        [(x0, yf, z), (x0, yb, z), (x0, yb, e), (x0, ym, d), (x0, yf, d)],
        [(x0, ym, d), (x1, ym, d), (x1, yf, d), (x0, yf, d)],
        [(x0, yb, e), (x1, yb, e), (x1, ym, d), (x0, ym, d)]])
    return turn(P), T


def buildings():
    """name -> ((P, T), attributes). The order gives the invented ids."""
    out = {}
    flat, slanted = [["roof_type", "horizontal"]], [["roof_type", "slanted"]]
    for i in range(9):                                     # party walls, x -46 to 3: crosses the L2, L1 and L0 seam x = 0
        x = -46 + 5.4 * i
        out[f"row-{i}"] = prism(rect(x, x + 5.4, 11, 24), 8.6 + 0.35 * (i * 7 % 5)), flat
    out["shop"] = prism(rect(6, 15, 11, 25), 10.8), flat + [["usage", "retail"]]
    out["gable"] = on_ground(*T10.gable_house(20, 29, 12, 21, 6.6, 12.5)), slanted
    out["ell"] = prism([(34, 11), (52, 11), (52, 19), (43, 19), (43, 33), (34, 33)], 11.5), flat
    out["mid"] = prism(rect(58, 88, 12, 30), 25.0), flat + [["floors", 7], ["floors_kind", "INFERRED"]]
    out["step"] = on_ground(*T10.step_building(94, 104, 114, 12, 24, 15.0, 7.6)), [["roof_type", "multiple horizontal"]]
    out["seam"] = prism(rect(121, 137, 12, 26), 9.4), flat                       # crosses the 128 m L2 seam
    a = np.linspace(0, 2 * np.pi, 16, endpoint=False)
    out["round"] = prism(np.c_[-70 + 8 * np.cos(a), 21 + 8 * np.sin(a)], 12.0), flat
    for i in range(6):                                     # south side: y < 0, another L2, L1 and L0 row
        x = 20 + 6.0 * i
        out[f"south-{i}"] = prism(rect(x, x + 6.0, -26, -12), 7.4 + 0.5 * (i % 3)), flat
    out["shed"] = prism(rect(-30, -26.5, -20, -16), 2.6), flat                   # too small for windows
    out["attic"] = attic(), slanted                                               # party wall with south-5
    out["tint"] = prism(rect(66, 75, -26, -12), 9.8), flat
    return out


def write_release(d, frame, blds, keys):
    """The release products of the place, in `frame`."""
    d.mkdir(parents=True)
    with mock.patch.multiple(T2, FRAME=frame, FD=frame.digest):       # the test helpers build features in this frame
        T2.make_release(d / "base")                                    # only for the instances and assets files
        F, K = T2._feature, []
        K.append(F("f-road-1", "road", *sheet(-150, 150, -5, 5, 0.0), [], [["synthetic", "road-1"]], "asphalt"))
        for k, (y0, y1) in enumerate(((5, 9), (-9, -5))):
            K.append(F(f"f-foot-{k}", "footway", *sheet(-150, 150, y0, y1, 0.12), [], [["synthetic", f"foot-{k}"]],
                       "pavement"))
        for k, (y0, y1) in enumerate(((9, 61), (-61, -9))):
            K.append(F(f"f-terr-{k}", "terrain", *sheet(-150, 150, y0, y1, 0.06, 4.0), [],
                       [["synthetic", f"terrain-{k}"]], "grass"))
        for k, (x0, x1, a, b) in enumerate(((-150, 0, "J1", "J2"), (0, 150, "J2", "J3"))):
            xs = np.linspace(x0, x1, 31)
            K.append(F(f"f-cl-{k}", "road_centerline", turn(np.c_[xs, 0 * xs, ground(xs, 0)]), np.zeros((0, 3), np.int64),
                       [["src_stt_naam", "Synthetic"], ["src_jte_id_beg", a], ["src_jte_id_end", b],
                        ["src_rijrichtng", "B"], ["src_bst_code", "RB"], ["over_deck_permille", 0], ["part", 0]],
                       [["nl.nwb.wegvakken", f"10{k}"]], "centerline"))
        for name, ((P, T), attrs) in blds.items():
            f = F("f-bld-" + name, "building", P, T, attrs, [keys[name]], "building")
            K.append(dict(f, observations=["obs-" + hashlib.sha256(name.encode()).hexdigest()]))
    K.sort(key=lambda f: f["feature_id"])
    rec = frame.to_record()
    (d / "features.arrow").write_bytes(pf.features_arrow([pf.feature_record_bytes(f) for f in K], rec))
    (d / "visual.glb").write_bytes(products_real.visual_glb(K, frame))
    (d / "collision.o3col").write_bytes(products_real.collision_o3col(K, frame))
    mat = {"road": "asphalt", "footway": "paving_block", "building": "facade_generic", "terrain": "paving_block",
           "road_centerline": "road_marking"}
    (d / "materials.json").write_text(json.dumps({
        "assignments": [[f["feature_id"], "o3e.mat." + mat[f["class"]], "r", "DEDUCED"] for f in K],
        "materials": T2.MATERIALS}))
    (d / "instances.arrow").write_bytes(pf.instances_arrow([], rec, []))
    shutil.copy(d / "base/assets.glb", d / "assets.glb")
    ends = turn([[x, 0., ground(x, 0.)] for x in (-100., 100.)])
    run = frame.local_to_ecef_q(ends) - np.array(frame.origin_q)
    (d / "markings.json").write_text(json.dumps({"frame": frame.digest, "frame_record": rec, "markings": [
        {"marking_id": "mk-1", "colour_class": "white", "width_mm": 100, "geometry_kind": "line",
         "pieces": [{"runs_q": [[int(v) for v in run.ravel()]]}]}]}))
    shutil.rmtree(d / "base")


def element_flags(d, rel_dir):
    """Write the roof observations (building "attic") and the roof colour facts (building "tint") -> adapter flags."""
    from beamng import roof_colour as RC, roof_elements as RE
    from beamng.release import Release
    rel = Release(rel_dir)
    a, (_, deck, eave) = ATTIC, attic_heights()

    def xy(x, y):
        return turn([[x, y, 0.]])[0, :2].tolist()

    axis = (np.array(xy(0., 1.)) - xy(0., 0.)).tolist()
    front = eave + (-23.9 - a["back"]) * math.tan(math.radians(a["pitch"]))        # the roof under the dormer's front
    rows = {fid: {"roof_sha256": RE.roof_digest(b), "observable": True, "objects": [], "parapets": []}
            for fid, b in RE.drawn_buildings(rel).items()}
    # Chimney and dormer stand 25 mm from the party wall x0 (roof_elements.INSET_M is 20 mm).
    rows["f-bld-attic"].update(
        objects=[{"kind": "chimney", "c": xy(a["x0"] + .325, -16.), "axis": axis, "size": [1., .6],
                  "z_top": deck + 1.2, "offset": 0.},
                 {"kind": "dormer", "c": xy(a["x0"] + .675, -23.), "axis": axis, "size": [1.8, 1.3],
                  "z_top": front + 1.6, "offset": 0., "down": [-v for v in axis]}],
        parapets=[{"a": xy(a["x0"], a["front"]), "b": xy(a["x1"], a["front"]), "rise": .9}])
    roofs = d / "roofs.json"
    roofs.write_text(json.dumps({"kind": RE.KIND, "frame": rel.frame_digest, "release": rel_dir.name, "shapes": None,
                                 "buildings": rows}))
    geo = RC.building_geometry(rel)
    rows = {f["feature_id"]: {"external_keys": f["external_keys"], "observations": f["observations"],
                              "footprint_sha256": RC.footprint_digest(geo[f["feature_id"]][1])}
            for f in rel.features()["features"] if f["class"] == "building"}
    rows["f-bld-tint"]["colour"] = TINT
    source = {"id": "synthetic", "date": "none", "licence": "none", "acknowledgement": "none", "note": "synthetic",
              "method_sha256": "0" * 64}
    facts, deny = d / "roof_colours.json", d / "roof_deny.json"
    facts.write_bytes(RC.canonical({"kind": RC.KIND, "frame": rel.frame_digest, "quant_step": RC.STEP, "source": source,
                                    "buildings": rows}))
    deny.write_text(json.dumps({"crs_epsg": RC.REGION_EPSG, "feature_keys": [], "discs": [], "polygons_wkt": []}))
    return ["--roof-elements", roofs,
            "--roof-colour-facts", facts, "--roof-colour-facts-sha256", hashlib.sha256(facts.read_bytes()).hexdigest(),
            "--roof-colour-denylist", deny, "--roof-colour-denylist-sha256", hashlib.sha256(deny.read_bytes()).hexdigest()]


# ---- truth ---------------------------------------------------------------------------------------------------------------
def _rows(tri):
    return np.round(np.asarray(tri, np.float64).reshape(-1, 9), 5).tolist()


def site_truth(work, rel, owned, conv, frame, to_site):
    """What the writers were given, per external key (see make)."""
    import shapely
    from beamng import roof_colour as RC
    doc = json.loads((work / "truth/truth.json").read_text())
    P = np.fromfile(work / "truth/outP.f64", "<f8").reshape(-1, 3)
    T = np.fromfile(work / "truth/outT.u32", "<u4").astype(np.int64).reshape(-1, 3)
    records, v, t = {}, 0, 0
    for b in doc["buildings"]:
        parts = []
        for o in b["out"]:
            parts.append([o["mat"], _rows(to_site(P[T[t:t + o["nt"]] + v]))])
            v, t = v + o["nv"], t + o["nt"]
        records[b["fid"]] = b["layout"], parts
    extras = {}                                            # only "attic" has roof elements
    for rows in conv["l2"].values():
        for mat, pos, _, _, idx in rows:
            if mat.startswith("o3e_v_roof_"):
                extras.setdefault(mat, []).extend(_rows(pos[np.asarray(idx).reshape(-1, 3)]))
    out = {}
    for f in pf.read_features(rel):
        if f["class"] != "building":
            continue
        fid, name = f["feature_id"], f["feature_id"].removeprefix("f-bld-")
        p = to_site(frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3)))
        tri = p[np.asarray(f["triangles"], np.int64).reshape(-1, 3)]
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        nz = n[:, 2] / np.linalg.norm(n, axis=1)
        up = nz > 1e-3
        foot = shapely.union_all([shapely.Polygon(a[:, :2]) for a in tri[up]])
        layout, facade = records[fid]
        mat = ROOF
        if name == "tint" and extras:
            mat = RC.PREFIX + "".join(f"{c:02x}" for c in RC.roof_rgb(TINT[:3])[0])
        key = [f["class"], *f["external_keys"][0]]
        out[key[2]] = {
            "name": name, "key": key, "cell": list(owned[fid]),
            "foot": np.round(shapely.geometry.polygon.orient(foot).exterior.coords[:-1], 5).tolist(),
            "area": round(foot.area, 4), "base_z": round(float(p[:, 2].min()), 5),
            "eave_z": round(float(tri[up][:, :, 2].min()), 5), "top_z": round(float(p[:, 2].max()), 5),
            "floors": layout["floors"], "wall_material": layout["wall_material"],
            "roof_material": mat, "roof": _rows(tri[nz >= ROOF_NZ]),
            "roof_elements": sorted(map(list, extras.items())) if name == "attic" else [], "facade": facade}
    return out


# ---- the site ------------------------------------------------------------------------------------------------------------
def make(out, *, osm_ids=True, elements=True, chunk_frame=False, log=lambda *a: None) -> dict:
    """Write the site folder `out` (must not exist) -> {"area", "build", "frame", "buildings": {key: truth}}.

    osm_ids: keys like ["org.osm.overpass", "way/900000001"], and one relation; else ["synthetic", name].
    elements: a parapet, a chimney and a dormer on "attic" and a coloured roof on "tint".
    chunk_frame: compile in the frame of a neighbouring chunk, so that the facades carry a fac.frame transform.
    Truth per building: name, key [class, source, key], cell, foot (counterclockwise, open ring), area, base_z, eave_z,
    top_z, floors (the raw record, in the frame it was compiled in), wall_material, roof_material, and triangles as rows of
    9 numbers: roof (GEO2 main roof), roof_elements and facade ([material, rows], with the steep roofs)."""
    out = Path(out).resolve()
    if out.exists():
        raise FileExistsError(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with flat_geoid(), tempfile.TemporaryDirectory(prefix="o3e_synth_", dir=os.environ.get("O3E_TEST_TMP")) as tmp:
        return _make(out, Path(tmp), osm_ids, elements, chunk_frame, log)


def _make(out, tmp, osm_ids, elements, chunk_frame, log):
    from compiler.web import build as WB, chunks as C, facades as FC, store as ST, stream as S
    region = json.loads(REGION.read_text())
    compiled = json.loads(REGION.read_text())
    if chunk_frame:
        compiled["bbox_mm"] = [v + d for v, d in zip(region["bbox_mm"], (620_000, -410_000) * 2)]
    site_frame, frame = C.region_frame(region)[1], C.region_frame(compiled)[1]

    def to_site(p):
        if not chunk_frame:
            return p
        return site_frame.ecef_q_to_local(frame.local_to_ecef_q(p.reshape(-1, 3))).reshape(p.shape)

    blds = buildings()
    keys = {name: ["synthetic", name] if not osm_ids else
            [OSM, f"{'relation' if name == 'ell' else 'way'}/{FIRST_ID + i}"] for i, name in enumerate(blds)}
    rel, work = tmp / "rel", tmp / "work"
    write_release(rel, frame, blds, keys)
    T2.make_textures(tmp / "tex")
    TX.make_library(tmp / "lib")
    (tmp / "route.json").write_text(json.dumps(dict(T2.ROUTE, trim_m=[4.0, 4.0])))
    # chunks.chunk_safe_flags without --us-markings, which needs a downloaded OSM file.
    flags = ["--materials", tmp / "tex", "--facades", "midatlantic_rowhouse", "--facade-scale", "--road-look",
             "granite_curb", "--daylight", "--material-library", tmp / "lib", "--brick-tint-bounds", "--facade-order",
             "--level", "o3e_synth", "--no-zip"] + (element_flags(tmp, rel) if elements else [])
    r = subprocess.run([sys.executable, "-I", "-B", REPO / "compiler/instr/facade_dump.py", "--continue", tmp / "truth",
                        "build", "--release", rel, "--out", tmp / "build", "--route", tmp / "route.json", *flags],
                       cwd=tmp, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("adapter build failed\n" + (r.stdout + r.stderr)[-3000:])
    if elements:
        # scan.open_only_problems refuses every site with colours measured on imagery. These colours are invented.
        report = WB._json(tmp / "build/build_report.json")
        del report["roof_colour"]
        (tmp / "build/build_report.json").write_text(json.dumps(report))

    plan = FC.Plan(tmp / "truth", tmp / "build", rel, log)
    chunk = [{"name": "c00", "i": 0, "j": 0, "core": [-math.inf, -math.inf, math.inf, math.inf],
              "box_mm": compiled["bbox_mm"]}]
    owned = C.facade_owners(C.owned_buildings(chunk, 0, region, rel), WB._json(tmp / "build/build_report.json"),
                            plan.fps, chunk, region)
    used = C.facade_used_mats(tmp / "truth", set(owned))
    work.mkdir()
    conv = C.convert(chunk, 0, region, compiled, rel, tmp / "build", work / "texcache", facades=plan,
                     extra_mats=sorted(used))
    conv["attribution"] = dict(mandatory_attribution=["SYNTHETIC TEST DATA, not a real place"], required_notices=[],
                               modification_notice="Synthetic", terms={}, assets=[], fact_credits=[],
                               courtesy_attribution=[], distribution_status="test")
    objects = C.facade_objects(plan, owned, rel, None, tmp, C.frame_gl(region, compiled), log)
    ST.write_store(work / "c00.o3cs", S.sections_from_owned(conv, plan.mats, used, objects))
    (work / "run.json").write_text(json.dumps({"grid": [1, 1], "chunks": [{"name": "c00"}]}))
    deny = tmp / "deny.json"
    deny.write_text(json.dumps({"crs_epsg": region["crs_epsg"], "feature_keys": [], "discs": [], "polygons_wkt": []}))
    (tmp / "deny.json.sha256").write_text(hashlib.sha256(deny.read_bytes()).hexdigest())
    for f in WB.THREE_FILES.values():
        (tmp / "three" / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp / "three" / f).write_bytes(b"/* stand-in */")
    rep = S.stitch_streamed(work, REGION, out, deny, tmp / "three", tmp, area=AREA, area_title="SYNTHETIC",
                            instr_format=2, log=log)
    for p in out.parent.glob(f".{out.name}.resume-*.json"):       # a hint for the next stitch of this deleted work folder
        p.unlink()
    return {"area": AREA, "build": rep["build"], "frame": {"digest": site_frame.digest, "record": site_frame.to_record()},
            "buildings": site_truth(tmp, rel, owned, conv, frame, to_site)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="write the synthetic format-2 test site")
    ap.add_argument("out", type=Path)
    ap.add_argument("--truth", type=Path, help="write the truth here (outside the site)")
    ap.add_argument("--synthetic-ids", action="store_true")
    ap.add_argument("--no-elements", action="store_true")
    ap.add_argument("--chunk-frame", action="store_true")
    a = ap.parse_args(argv)
    if a.truth is not None and a.truth.resolve().is_relative_to(a.out.resolve()):
        ap.error("--truth must be outside the site")
    truth = make(a.out, osm_ids=not a.synthetic_ids, elements=not a.no_elements, chunk_frame=a.chunk_frame, log=print)
    if a.truth is not None:
        a.truth.write_text(json.dumps(truth, separators=(",", ":"), sort_keys=True) + "\n")
    print(f"{a.out}: build {truth['build']}, {len(truth['buildings'])} buildings")


if __name__ == "__main__":
    main()
