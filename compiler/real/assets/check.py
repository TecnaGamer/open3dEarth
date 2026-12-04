"""M3-V release check (read-only): the instance/asset/material products are consistent with the authority.

compiler/validate is not modified by M3-V; this check covers the optional product group:
  * group all-or-none and digest-bound by the manifest;
  * instances.arrow rows == instance_rows(features.arrow) exactly (derived, never a second authority);
  * assets.glb node names == asset index == library asset ids (content addresses recomputed from canonical records);
  * M3-V2: VISUAL-ONLY instances (benches) are 2-vertex line features, collision 'none', anchor = line midpoint;
    kind PROCEDURAL <=> a geometry-defining property is PROCEDURAL (GEOMETRY_EVIDENCE);
  * every PHYSICAL instance feature: anchor on the proxy axis (<= 1 mm horizontally, between proxy bottom and top), proxy is the
    only collision geometry (o3col surface table lists the feature; assets never appear), evidence string complete,
    kind consistent with evidence (PROCEDURAL existence -> kind PROCEDURAL);
  * materials.json covers every feature with a known material id.
Usage: python -I -B -c "...check.main()" <release dir or build dir>
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np

from ... import product_formats as pf
from ...build import OPTIONAL_RELEASE_FILES
from .. import materials as M
from . import instances as I
from . import library as L

TREE_EVIDENCE = {"existence", "position", "height", "crown_diameter", "crown_form", "trunk_diameter", "species_class",
                 "leaf_type", "seasonal_trait", "yaw", "seed"}
FURN_EVIDENCE = {"existence", "position", "height", "type_class", "yaw", "diameter"}
BENCH_EVIDENCE = {"existence", "position", "height", "type_class", "yaw", "length"}     # M3-V2 VISUAL-ONLY line feature
# properties that define the feature GEOMETRY (kind PROCEDURAL <=> one of them is PROCEDURAL; existence PROCEDURAL ->
# kind PROCEDURAL); attribute-only properties (species, yaw of a proxy prism, seed) never change the geometry kind
GEOMETRY_EVIDENCE = {"tree": ("existence", "position", "height", "crown_diameter"),
                     "bench": ("existence", "position", "yaw", "length"),
                     "sign": ("existence", "position", "yaw", "length")}
VISUAL_ONLY_CLASSES = ("bench", "sign")                    # M3-V2: 2-vertex line instances, never collision
GEOMETRY_EVIDENCE_DEFAULT = ("existence", "position", "height")


LABELS = ("OBSERVED", "INFERRED", "PROCEDURAL", "UNKNOWN")


def _glb_json(b: bytes) -> dict:
    magic, ver, total = struct.unpack_from("<4sII", b, 0)
    if magic != b"glTF" or ver != 2 or total != len(b):
        raise ValueError("assets.glb: bad header")
    n, typ = struct.unpack_from("<I4s", b, 12)
    if typ != b"JSON":
        raise ValueError("assets.glb: first chunk not JSON")
    return json.loads(b[20:20 + n])


def check_release(path) -> dict:
    from ...validate.artifacts import resolve_release
    rel = resolve_release(path)
    man = json.loads((rel / "manifest.json").read_bytes())
    prods = man["products"]
    problems, stats = [], {}
    present = [n for n in OPTIONAL_RELEASE_FILES if n in prods]
    if not present:
        return {"status": "NOT_APPLICABLE", "problems": [], "stats": {}}
    if len(present) != len(OPTIONAL_RELEASE_FILES):
        problems.append(f"partial optional group {present}")
    for n in present:
        b = (rel / n).read_bytes()
        if "sha256:" + hashlib.sha256(b).hexdigest() != prods[n]["digest"]:
            problems.append(f"{n}: digest != manifest")
    frame_rec = man["frame"]["record"]
    feats = pf.read_features(rel)
    byid = {f["feature_id"]: f for f in feats}
    # instances == derived rows
    try:
        inst = pf.read_instances_arrow((rel / "instances.arrow").read_bytes())
    except pf.ProductFormatError as e:
        return {"status": "FAIL", "problems": problems + [str(e)], "stats": stats}
    want = I.instance_rows(feats)
    got = inst["rows"]
    if inst["frame_record"] != frame_rec:
        problems.append("instances.arrow frame != manifest frame")
    if len(got) != len(want):
        problems.append(f"instances rows {len(got)} != derived {len(want)}")
    mism = [w["feature_id"] for w, g in zip(want, got) if w != g]
    if mism:
        problems.append(f"{len(mism)} instance rows differ from features (first {mism[:3]})")
    stats["instances"] = len(got)
    # assets
    idx = {a["asset_id"]: a for a in L.asset_index()}
    if {a["asset_id"] for a in inst["assets"]} != set(idx):
        problems.append("instances.arrow asset index != library")
    g = _glb_json((rel / "assets.glb").read_bytes())
    names = sorted(n["name"] for n in g["nodes"])
    if names != sorted(idx):
        problems.append("assets.glb node names != library asset ids")
    for name, (aid, rec, b) in L.library().items():
        if "sha256:" + hashlib.sha256(b).hexdigest() != aid:
            problems.append(f"asset {name}: content address mismatch")
    used = sorted({r["asset_id"] for r in got})
    stats["assets_used"] = len(used)
    if set(used) - set(idx):
        problems.append("instance references an asset missing from the store")
    # per-instance geometry / evidence
    col = pf.read_o3col((rel / "collision.o3col").read_bytes())
    surf_ids = {s["feature_id"] for s in col["header"]["surfaces"]} if "header" in col else None
    origin = np.array(frame_rec["origin_q"], np.int64)
    bad_axis, bad_ev, bad_kind, no_col, bad_vis = [], [], [], [], []
    for r in got:
        f = byid[r["feature_id"]]
        p = np.asarray(f["positions_q"], np.int64)
        a = np.array(r["anchor_q"], np.int64)
        attrs = {k: v for k, v in f["attributes"]}
        ev = I.parse_evidence(attrs.get("evidence", ""))
        geo = GEOMETRY_EVIDENCE.get(f["class"], GEOMETRY_EVIDENCE_DEFAULT)
        if (ev.get("existence") == "PROCEDURAL" and f["kind"] != "PROCEDURAL") or \
                ((f["kind"] == "PROCEDURAL") != any(ev.get(k) == "PROCEDURAL" for k in geo)):
            bad_kind.append(r["feature_id"])
        if attrs.get("content_class") != "PHYSICAL":
            # VISUAL-ONLY instance (bench): a 2-vertex line, no triangles, anchor = line midpoint, never in collision
            need = BENCH_EVIDENCE if f["class"] in VISUAL_ONLY_CLASSES else None
            if (need is None or len(f["triangles"]) or len(p) != 2 or r["collision"] != "none"
                    or (surf_ids is not None and r["feature_id"] in surf_ids)):
                bad_vis.append(r["feature_id"])
            elif np.abs(p.sum(0) - 2 * a).max() > 2 * 1024:
                bad_axis.append((r["feature_id"], -1, -1))
            if need is None or set(ev) != need or not all(v in LABELS for v in ev.values()):
                bad_ev.append(r["feature_id"])
            continue
        if r["collision"] != "feature-proxy" or len(p) != 17 or len(f["triangles"]) != 24:
            bad_vis.append(r["feature_id"])            # PHYSICAL = exactly the 8-gon prism + cap (instances.prism_xyz)
            continue
        # proxy = 8 bottom + 8 top + cap centre (instances.prism_xyz); axis through ring centroids
        bot, top = p[:8].mean(0), p[8:16].mean(0)
        axis = top - bot
        u = axis / np.linalg.norm(axis)
        rel_a = (a - bot).astype(np.float64)
        along = float(rel_a @ u)
        perp = float(np.linalg.norm(rel_a - along * u))
        if perp > 1024 * 1.0 * 1 or not (0 <= along <= np.linalg.norm(axis)):   # 1 mm = 2^10 quanta (Q_EXP = -17 -> 7.6 um)
            bad_axis.append((r["feature_id"], round(perp), round(along)))
        need = TREE_EVIDENCE if f["class"] == "tree" else FURN_EVIDENCE
        if set(ev) != need or not all(v in LABELS for v in ev.values()):
            bad_ev.append(r["feature_id"])
        if surf_ids is not None and r["feature_id"] not in surf_ids:
            no_col.append(r["feature_id"])
    for lab, lst in (("anchor off proxy axis", bad_axis), ("evidence incomplete", bad_ev),
                     ("kind/evidence inconsistent", bad_kind), ("proxy missing from collision", no_col),
                     ("content class / collision / line shape inconsistent", bad_vis)):
        if lst:
            problems.append(f"{len(lst)} {lab} (first {lst[:3]})")
    # materials
    md = json.loads((rel / "materials.json").read_bytes())
    ids = {m["id"] for m in md["materials"]}
    rows = {r[0]: r for r in md["assignments"]}
    if set(rows) != set(byid):
        problems.append("materials.json assignments != feature set")
    unknown = [r[0] for r in md["assignments"] if r[1] is not None and r[1] not in ids]
    if unknown:
        problems.append(f"{len(unknown)} assignments reference unknown material ids")
    stats["material_evidence"] = {}
    for r in md["assignments"]:
        stats["material_evidence"][r[3]] = stats["material_evidence"].get(r[3], 0) + 1
    if md["materials"] != M.table():
        problems.append("materials.json table != compiler material table")
    stats["instance_classes"] = {}
    for r in got:
        stats["instance_classes"][r["class"]] = stats["instance_classes"].get(r["class"], 0) + 1
    return {"status": "FAIL" if problems else "PASS", "problems": problems, "stats": stats}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    res = check_release(argv[0])
    print(json.dumps(res, sort_keys=True))
    return 0 if res["status"] in ("PASS", "NOT_APPLICABLE") else 1
