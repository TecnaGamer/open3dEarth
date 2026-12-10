"""HGT-1 (DESIGN_HGT1.md): building HEIGHT facts. One owner for (a) the lidar wall-top reduction that produces
INFERRED height facts (and checks hand-entered OBSERVED overrides against the same measurement), (b) the check of a
height fact file at build time, (c) the re-extrusion of the released box (`HeightedRelease`): one scalar per building
moves the z of its top ring, visual AND collision, topology and XY unchanged. Without `--height-facts` nothing here
runs. lidar_shapes.py and its gates are read, never changed.

File: kind o3e-facade-observations@1 (the facade fact record schema, licence classes and credits), fact name
`height` only: value = wall-top height in metres above the released building base (min z of its released mesh)."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import numpy as np

if __name__ == "__main__" and __package__ in (None, ""):     # run as a script: as a module of the adapter package
    _root = Path(__file__).resolve().parents[3]
    for _p in (str(_root), str(_root / "compiler" / "adapters")):
        if _p not in sys.path:
            sys.path.insert(0, _p)
    from beamng import height_facts as _m
    sys.exit(_m.main())

from . import facade as FA                             # noqa: E402
from . import lidar_shapes as LS                       # noqa: E402
from . import spec as SP                               # noqa: E402

FACT = "height"
PRODUCER = "o3e-height-facts-producer@1"
LABELS = ("OBSERVED", "INFERRED")
SOURCE_KEY = "usgs_3dep"                # default source key of the cloud record (--source-key)
# Pre-registered parameters (DESIGN_HGT1.md 2.3/2.4; fixed before any build). Reduction R = BENCH-1 M3, generalised.
PARAMS = {
    "simplify_m": 0.15, "edge_min_m": 3.0, "band_m": [0.75, 2.5], "along": [0.1, 0.9], "min_pts": 10,
    "coverage_min": 0.70, "tol_m": 1.0, "homog_min": 0.80, "h_min_m": 2.5, "h_max_m": 400.0,
    "top_margin_m": 0.5, "round_m": 0.05, "cluster_m": 0.05,
}
REASONS = ("HGT_SHELL_OWNS", "HGT_NOT_ELIGIBLE", "HGT_RELEASE_NOT_SINGLE_EXTRUSION", "HGT_NO_MEASUREMENT",
           "HGT_MULTI_PART", "HGT_DISAGREES_LIDAR", "HGT_RANGE", "HGT_ABOVE_LIDAR_TOP", "HGT_NO_GAIN", "HGT_LANE")


class HeightFactError(ValueError):
    pass


# ======================================================================================================================
# fact file (loader; also reads producer overrides)
# ======================================================================================================================
def _no_duplicates(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise HeightFactError(f"duplicate JSON keys: {sorted({k for k in keys if keys.count(k) > 1})[:5]}")
    return dict(pairs)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def read_facts(path, sha256, frame_digest, building_ids, open_only=False):
    """-> ({feature id: fact record (licence_class = effective class)}, report). Fails closed on the whole file:
    sha256 pin, size and strict JSON, duplicate keys, kind, frame, record schema, fact name, value range, label,
    cited declared source, released building id."""
    if not sha256:
        raise HeightFactError("a height fact file needs its sha256 (--height-facts-sha256)")
    try:
        raw = SP.read_bytes(path)
        if hashlib.sha256(raw).hexdigest() != sha256:
            raise HeightFactError(f"{Path(path).name}: sha256 mismatch")
        doc = SP.parse(raw, Path(path).name)
        json.loads(raw, object_pairs_hook=_no_duplicates)
    except SP.SpecError as e:
        raise HeightFactError(str(e)) from None
    if not isinstance(doc, dict) or doc.get("kind") != FA.OBS_KIND:
        raise HeightFactError(f"not an {FA.OBS_KIND} file")
    if doc.get("frame") != frame_digest:
        raise HeightFactError(f"height facts are for release frame {doc.get('frame')!r}, not {frame_digest!r}")
    buildings, sources = doc.get("buildings"), doc.get("sources", {})
    if not isinstance(buildings, dict) or not isinstance(sources, dict) or \
            not all(isinstance(v, (str, dict)) for v in sources.values()):
        raise HeightFactError("buildings and sources must be objects (source records text or objects)")
    out, dropped, kept = {}, 0, {}
    for fid, b in sorted(buildings.items()):
        if not isinstance(b, dict) or set(b) != {"facts"} or not isinstance(b["facts"], dict) \
                or set(b["facts"]) != {FACT}:
            raise HeightFactError(f"building {fid}: a height file holds exactly one fact, {FACT!r}")
        if fid not in building_ids:
            raise HeightFactError(f"{fid} is not a building of this release")
        f = b["facts"][FACT]
        if not isinstance(f, dict) or not set(f) <= set(FA.FACT_KEYS):
            raise HeightFactError(f"bad fact record on {fid}")
        if not (isinstance(f.get("source"), str) and f["source"].strip()) or f.get("licence_class") not in FA.CLASS_RANK:
            raise HeightFactError(f"height fact on {fid} lacks a source text or licence class")
        lab = f.get("label")
        if not (isinstance(lab, str) and lab.split(" ", 1)[0] in LABELS):
            raise HeightFactError(f"height fact on {fid}: label must start with OBSERVED or INFERRED")
        ids = f.get("ids")
        if not (isinstance(ids, list) and ids and all(isinstance(i, str) for i in ids)):
            raise HeightFactError(f"height fact on {fid}: ids must be a non-empty list of text")
        if not any(sep and ns in sources for ns, sep, _ in (i.partition(":") for i in ids)):
            raise HeightFactError(f"height fact on {fid} cites no declared source (ids <source key>:...)")
        v = f.get("value")
        if not (_num(v) and PARAMS["h_min_m"] <= v <= PARAMS["h_max_m"]):
            raise HeightFactError(f"height fact on {fid}: value {v!r} outside [{PARAMS['h_min_m']}, "
                                  f"{PARAMS['h_max_m']}] m")
        for k in ("method", "note", "confidence", "replaces"):
            if k in f and not isinstance(f[k], str):
                raise HeightFactError(f"height fact on {fid}: {k} must be text")
        try:
            FA._check_credit(fid, FACT, f)
        except ValueError as e:
            raise HeightFactError(str(e)) from None
        cls = FA.fact_class(f, sources)
        f = dict(f, licence_class=cls)
        if open_only and cls != "OPEN":
            dropped += 1
            continue
        out[fid] = f
        kept[cls] = kept.get(cls, 0) + 1
    rep = {"file": Path(path).name, "sha256": sha256, "open_only": bool(open_only), "facts_kept": dict(sorted(kept.items())),
           "private_facts_dropped": dropped,
           "sources": {k: v for k, v in sorted(sources.items()) if not open_only or FA._open_source(v)}}
    return out, rep


# ======================================================================================================================
# released box: single extrusion test and the re-extrusion wrapper
# ======================================================================================================================
def extrusion(z):
    """z of every vertex of one building's released mesh -> (base, top) when it is a single extrusion (one top
    cluster, every other vertex in one base cluster, within PARAMS cluster_m), else None."""
    z = np.asarray(z, np.float64)
    if not len(z):
        return None
    c = PARAMS["cluster_m"]
    base, top = float(z.min()), float(z.max())
    rest = z[z < top - c]
    if top - base < PARAMS["h_min_m"] or (len(rest) and float(rest.max()) > base + c):
        return None
    return base, top


def _building_z(rel):
    vz, cz = {}, {}
    for vm in rel.visual_meshes():
        if vm["class"] == "building" and len(vm["T"]):
            vz.setdefault(vm["feature_id"], []).append(np.asarray(vm["P"], np.float64)[np.unique(vm["T"]), 2])
    V, T, _, fid = rel.collision_soup()
    return {k: np.concatenate(v) for k, v in vz.items()}, (V, T, fid)


class HeightedRelease:
    """A release (or ShapedRelease) whose fact buildings have their top ring moved to base + value: visual_meshes()
    and collision_soup() both; arrays copied, topology, order and XY unchanged. Everything else is delegated."""

    def __init__(self, rel, shifts, report):
        self._rel, self.height_shifts, self.height_report = rel, shifts, report

    def __getattr__(self, k):
        return getattr(self._rel, k)

    def visual_meshes(self, skip_feature_ids=()):
        for vm in self._rel.visual_meshes(skip_feature_ids):
            s = self.height_shifts.get(vm["feature_id"]) if vm["class"] == "building" else None
            if s is None:
                yield vm
                continue
            P = np.array(vm["P"], np.float64, copy=True)
            P[P[:, 2] >= s[0], 2] += s[1]
            yield dict(vm, P=P)

    def collision_soup(self):
        V, T, phys, fid = self._rel.collision_soup()
        if not self.height_shifts:
            return V, T, phys, fid
        V, T = np.array(V, np.float64, copy=True), np.array(T, copy=True)
        for k in sorted(self.height_shifts):
            thr, d = self.height_shifts[k]
            m = fid == k
            vi = np.unique(T[m])
            shared = vi[np.isin(vi, T[~m])]
            if len(shared):                                   # never move another feature's vertex: duplicate it
                new = np.arange(len(V), len(V) + len(shared))
                V = np.concatenate([V, V[shared]])
                remap = dict(zip(shared.tolist(), new.tolist()))
                sub = T[m]
                T[m] = np.vectorize(lambda i: remap.get(int(i), int(i)))(sub) if sub.size else sub
                vi = np.unique(T[m])
            up = vi[V[vi, 2] >= thr]
            V[up, 2] += d
        return V, T, phys, fid


def apply(rel, path, sha256=None, open_only=False, log=print):
    """The one integration call for build.py: -> a HeightedRelease (or `rel` itself when path is None). Fails closed
    on the file (read_facts), on a building the lidar shell owns, a stepped release, collision and visual tops that
    disagree, or a new top below base + h_min_m."""
    if path is None:
        return rel
    feats = rel.features()["features"]
    bids = {f["feature_id"] for f in feats if f["class"] == "building"}
    facts, rep = read_facts(path, sha256, rel.frame_digest, bids, open_only)
    owned = set(getattr(rel, "shapes", None) or ())
    if owned & set(facts):
        raise HeightFactError(f"buildings with a height fact are lidar-corrected shells: {sorted(owned & set(facts))[:5]}")
    vz, (V, T, fid) = _building_z(rel)
    shifts, applied = {}, {}
    for k in sorted(facts):
        ex = extrusion(vz.get(k, []))
        if ex is None:
            raise HeightFactError(f"{k}: released mesh is not a single extrusion (HGT_RELEASE_NOT_SINGLE_EXTRUSION)")
        base, top = ex
        cz = V[np.unique(T[fid == k]), 2] if (fid == k).any() else np.zeros(0)
        cex = extrusion(cz)
        if cex is None or abs(cex[0] - base) > PARAMS["cluster_m"] or abs(cex[1] - top) > PARAMS["cluster_m"]:
            raise HeightFactError(f"{k}: released collision is not the same single extrusion as the visual mesh")
        v = float(facts[k]["value"])
        shifts[k] = (top - PARAMS["cluster_m"], round(base + v - top, 6))
        applied[k] = {"value_m": v, "box_m": round(top - base, 3), "delta_m": round(base + v - top, 3),
                      "base_z": round(base, 3), "label": facts[k]["label"], "licence_class": facts[k]["licence_class"]}
    rep = dict(rep, applied=applied, facts=facts,
               label="height facts: OBSERVED (hand) or INFERRED (lidar wall-top reduction), DESIGN_HGT1.md")
    log(f"height facts: {len(applied)} buildings re-extruded "
        + ", ".join(f"{k[-4:]} {a['box_m']:.2f}->{a['value_m']:.2f} m" for k, a in applied.items()))
    return HeightedRelease(rel, shifts, rep)


def credit(fac_report, hrel):
    """ATTR-4 path: record every applied height fact under report.facades.buildings[fid].observed.height and count it
    in report.facades.observations credits and sources (the readers attribution.facts_from_report and the README)."""
    rep = getattr(hrel, "height_report", None)
    if not rep or not rep["applied"]:
        return
    obs = fac_report.setdefault("observations", {})
    obs.setdefault("sources", {})
    for k, v in rep["sources"].items():
        if k in obs["sources"] and obs["sources"][k] != v:
            raise HeightFactError(f"source key {k!r} means different records in the facade and height fact files")
        obs["sources"][k] = v
    cred = {(c["source"], c.get("licence") or "", c["licence_class"]): c for c in obs.setdefault("credits", [])}
    for fid in sorted(rep["applied"]):
        f = rep["facts"][fid]
        b = fac_report.setdefault("buildings", {}).get(fid)
        if b is None:
            raise HeightFactError(f"{fid}: height fact applied but the facade report has no record of the building")
        b.setdefault("observed", {})[FACT] = {k: f[k] for k in ("value", "source", "licence_class", "licence",
                                                               "attribution", "label", "ids", "method") if k in f}
        key = (f["source"], f.get("licence") or "", f["licence_class"])
        c = cred.setdefault(key, {"source": f["source"], "licence": f.get("licence"), "licence_class": f["licence_class"],
                                  "facts": 0, "attribution": []})
        c["facts"] += 1
        at = f.get("attribution") or []
        c["attribution"] = sorted(set(c["attribution"]) | set([at] if isinstance(at, str) else at))
    obs["credits"] = [cred[k] for k in sorted(cred)]


def readme_lines(rep) -> list:
    if not rep or not rep.get("applied"):
        return []
    lines = ["", "## Building heights from height facts (HGT-1)",
             "- These buildings keep their released footprint; only their wall height is set from a height fact "
             "(INFERRED: lidar wall-top reduction; OBSERVED: hand-entered and checked against the lidar). Per "
             "building in `build_report.json` `height_facts.applied`; credits under the observed facts above."]
    for k, a in sorted(rep["applied"].items()):
        lines.append(f"- {k}: {a['box_m']:.2f} m -> {a['value_m']:.2f} m above base ({a['label'].split(' ', 1)[0]}).")
    return lines


# ======================================================================================================================
# producer: lidar wall-top reduction R and the decision rule
# ======================================================================================================================
def edge_tops(fp, cloud, base, prm=PARAMS):
    """Reduction R (BENCH-1 M3, generalised): per footprint edge >= edge_min_m, the median z of the building points
    in a band band_m inward over `along` of the edge -> [{len, top (above base) or None, n}] in ring order."""
    import shapely
    fps = fp.simplify(prm["simplify_m"])
    out = []
    for p in getattr(fps, "geoms", [fps]):
        for ring in [p.exterior] + list(p.interiors):
            c = np.asarray(ring.coords, np.float64)
            for i in range(len(c) - 1):
                a, b = c[i, :2], c[i + 1, :2]
                L = float(np.linalg.norm(b - a))
                if L < prm["edge_min_m"]:
                    continue
                t = (b - a) / L
                nrm = np.array([t[1], -t[0]])
                if fps.contains(shapely.Point(*((a + b) / 2 + 0.3 * nrm))):
                    nrm = -nrm                                   # nrm points out of the building
                lo, hi = prm["band_m"]
                s0, s1 = prm["along"]
                band = shapely.Polygon([a + t * s0 * L - nrm * lo, a + t * s1 * L - nrm * lo,
                                        a + t * s1 * L - nrm * hi, a + t * s0 * L - nrm * hi])
                idx = cloud.in_poly(band, LS.CLS_BUILDING)
                z = cloud.xyz[idx, 2]
                out.append({"len": round(L, 3), "n": int(len(z)),
                            "top": round(float(np.median(z)) - base, 3) if len(z) >= prm["min_pts"] else None})
    return out


def edge_stats(edges, prm=PARAMS):
    """-> {measured_share, median_m (length-weighted lower median), homog_share, edges, measured}."""
    tot = sum(e["len"] for e in edges)
    me = [e for e in edges if e["top"] is not None]
    ml = sum(e["len"] for e in me)
    st = {"edges": len(edges), "measured": len(me), "measured_share": round(ml / tot, 3) if tot else 0.0,
          "median_m": None, "homog_share": None}
    if not me:
        return st
    o = sorted(range(len(me)), key=lambda i: (me[i]["top"], i))
    acc, med = 0.0, None
    for i in o:
        acc += me[i]["len"]
        if acc >= 0.5 * ml:
            med = me[i]["top"]
            break
    st["median_m"] = med
    st["homog_share"] = round(sum(e["len"] for e in me if abs(e["top"] - med) <= prm["tol_m"]) / ml, 3)
    return st


def decide(shape_rec, single_extrusion, box_m, stats, lidar_top_m, override=None, prm=PARAMS):
    """The decision rule (DESIGN_HGT1.md 2.3), pure. -> (value or None, reason code or None). Checks in order; the
    first failing one is the reason. `override`: a hand OBSERVED value (skips only the G6-only eligibility)."""
    status = (shape_rec or {}).get("status")
    reasons = (shape_rec or {}).get("reasons") or []
    if status == "corrected":
        return None, "HGT_SHELL_OWNS"
    if override is None and not (status == "kept" and reasons and all(str(r).startswith("G6") for r in reasons)):
        return None, "HGT_NOT_ELIGIBLE"
    if not single_extrusion:
        return None, "HGT_RELEASE_NOT_SINGLE_EXTRUSION"
    if stats.get("median_m") is None or stats["measured_share"] < prm["coverage_min"] or lidar_top_m is None:
        return None, "HGT_NO_MEASUREMENT"
    if stats["homog_share"] < prm["homog_min"]:
        return None, "HGT_MULTI_PART"
    m = stats["median_m"]
    if override is not None and abs(override - m) > prm["tol_m"]:
        return None, "HGT_DISAGREES_LIDAR"
    v = override if override is not None else round(round(m / prm["round_m"]) * prm["round_m"], 3)
    if not (prm["h_min_m"] <= v <= prm["h_max_m"]):
        return None, "HGT_RANGE"
    if v > lidar_top_m + prm["top_margin_m"]:
        return None, "HGT_ABOVE_LIDAR_TOP"
    if abs(v - box_m) <= prm["tol_m"]:
        return None, "HGT_NO_GAIN"
    return v, None


def _write_atomic(path, raw: bytes):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def produce(rel, cloud, shapes_path, shapes_sha256, lane, source, source_key=SOURCE_KEY, source_id="",
            overrides=None, out_path=None, log=print):
    """-> (doc, sha256). Candidates: buildings refused only by G6 in the shapes file, plus every override id."""
    import shapely
    from . import check as CK
    raw = SP.read_bytes(shapes_path, SP.MAX_SOURCE_BYTES)
    if hashlib.sha256(raw).hexdigest() != shapes_sha256:
        raise HeightFactError(f"{shapes_path}: sha256 mismatch")
    sdoc = SP.parse(raw, Path(shapes_path).name)
    if sdoc.get("frame") != rel.frame_digest:
        raise HeightFactError("shapes file is for another release frame")
    srec = sdoc.get("buildings") or {}
    sprm = sdoc.get("params") or {}
    if sprm.get("building_classes") is not None:          # the shell gates' building points (rule L1)
        log(json.dumps({"building_points": cloud.select_building(sprm)}))
    feats = rel.features()["features"]
    bids = {f["feature_id"] for f in feats if f["class"] == "building"}
    ov, ov_rep = ({}, None) if overrides is None else read_facts(overrides[0], overrides[1], rel.frame_digest, bids)
    cand = sorted({k for k, r in srec.items() if r.get("status") == "kept" and r.get("reasons")
                   and all(str(x).startswith("G6") for x in r["reasons"])} | set(ov))
    vz, (V, T, fid) = _building_z(rel)
    meshes = {}
    for vm in rel.visual_meshes():
        if vm["feature_id"] in cand and vm["class"] == "building" and len(vm["T"]):
            a = meshes.setdefault(vm["feature_id"], ([], []))
            a[1].append(vm["T"] + sum(len(p) for p in a[0]))
            a[0].append(vm["P"])
    _, _, phys, _ = rel.collision_soup()
    keep = ~np.isin(fid, list(bids)) & (phys != "water_surface")
    tris = V[T[keep]]
    nz = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])[:, 2]
    ground = CK.Ground(tris[nz > 0])
    route = {"lane": lane, "s": np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(lane[:, :2], axis=0), axis=1))])}
    measure, buildings = {}, {}
    for k in cand:
        r = srec.get(k)
        ex = extrusion(vz.get(k, []))
        rec = {"shapes_status": (r or {}).get("status"), "shapes_reasons": (r or {}).get("reasons"),
               "single_extrusion": ex is not None}
        if k not in meshes:
            rec["reason"] = "HGT_NO_MEASUREMENT"
            measure[k] = rec
            continue
        b = LS.Building(k, np.concatenate(meshes[k][0]), np.concatenate(meshes[k][1]))
        edges = edge_tops(b.footprint, cloud, b.base)
        st = edge_stats(edges)
        lt = ((r or {}).get("measure") or {}).get("lidar_top_z")
        lt = None if lt is None else round(float(lt) - b.base, 3)
        box = round(b.top - b.base, 3)
        o = ov.get(k)
        v, why = decide(r, ex is not None, box, st, lt, None if o is None else float(o["value"]))
        if v is not None:                                    # G7: the re-extruded box against the lane envelope
            sel = fid == k
            tk = V[T[sel]].copy()
            tk[..., 2] = np.where(tk[..., 2] >= b.top - PARAMS["cluster_m"], tk[..., 2] + (b.base + v - b.top),
                                  tk[..., 2])
            ob = CK.route_obstruction(tk, np.full(len(tk), k, dtype=object), ground, route)
            rec["lane_clearance"] = {"candidates": ob.get("candidates", 0), "hits": len(ob["hits"])}
            if not ob["pass"] or ob["hits"]:
                v, why = None, "HGT_LANE"
        rec.update(base_z=round(b.base, 3), box_m=box, lidar_top_m=lt, stats=st, edges=edges,
                   override=None if o is None else o["value"])
        if why:
            rec["reason"] = why
        else:
            rec["value_m"] = v
            if o is not None:
                buildings[k] = {"facts": {FACT: {kk: vv for kk, vv in o.items()}}}
            else:
                buildings[k] = {"facts": {FACT: {
                    "value": v, "source": source["name"], "licence_class": source["licence_class"],
                    "licence": source["licence"], "attribution": source["attribution"],
                    "label": "INFERRED (lidar wall-top reduction R, DESIGN_HGT1.md 2.3)",
                    "ids": [f"{source_key}:{source_id}" if source_id else f"{source_key}:cloud"],
                    "method": ("length-weighted median over footprint edges >= {edge_min_m} m of the median z of "
                               "building points (shapes-file rule L1) {band_m[0]}-{band_m[1]} m inside the wall, "
                               "{along[0]}-{along[1]} of its length, >= {min_pts} points; homogeneity: >= {homog_min} "
                               "of the measured length within {tol_m} m; minus the released base").format(**PARAMS),
                    "note": f"measured share {st['measured_share']}, homogeneity {st['homog_share']}, "
                            f"{st['measured']} of {st['edges']} edges; box {box} m"}}}
        measure[k] = rec
        log(f"{k} box {box} lidar median {st['median_m']} share {st['measured_share']} homog {st['homog_share']} "
            f"-> {v if v is not None else why}")
    sources = {source_key: {kk: source[kk] for kk in sorted(source)}}
    if ov_rep:
        for kk, vv in ov_rep["sources"].items():
            if kk in sources and sources[kk] != vv:
                raise HeightFactError(f"override source key {kk!r} clashes with the cloud source record")
            sources[kk] = vv
    doc = {"kind": FA.OBS_KIND, "frame": rel.frame_digest, "release": rel.dir.name, "producer": PRODUCER,
           "params": PARAMS, "shapes_sha256": shapes_sha256, "sources": sources, "buildings": buildings,
           "measure": measure,
           "summary": {"candidates": len(cand), "facts": len(buildings),
                       "refused": {c: sum(1 for m in measure.values() if m.get("reason") == c) for c in REASONS
                                   if any(m.get("reason") == c for m in measure.values())}}}
    raw = (json.dumps(doc, separators=(",", ":"), sort_keys=True) + "\n").encode()
    sha = hashlib.sha256(raw).hexdigest()
    if out_path is not None:
        _write_atomic(out_path, raw)
        _write_atomic(str(out_path) + ".sha256", (sha + "\n").encode())
    return doc, sha


def main(argv=None):
    ap = argparse.ArgumentParser(prog="height_facts")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="lidar wall-top reduction -> height facts (DESIGN_HGT1.md 2.3)")
    r.add_argument("--release", required=True)
    r.add_argument("--points", required=True, help="release-frame cloud (lidar_shapes.py frame)")
    r.add_argument("--shapes", required=True)
    r.add_argument("--shapes-sha256", required=True)
    r.add_argument("--route", required=True, help="JSON with a lane polyline (a build's route.json)")
    r.add_argument("--source-json", required=True,
                   help="source record of the cloud: name, licence_class, licence, attribution, id")
    r.add_argument("--source-key", default=SOURCE_KEY)
    r.add_argument("--overrides", default=None, help="hand OBSERVED height facts (o3e-facade-observations@1)")
    r.add_argument("--overrides-sha256", default=None)
    r.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    from .release import Release
    rel = Release(a.release)
    cloud = LS.Cloud.load(a.points, rel.frame_digest)
    lane = np.asarray(json.loads(Path(a.route).read_text())["lane"], np.float64)
    src = json.loads(Path(a.source_json).read_text())
    sid = src.pop("id", "")
    doc, sha = produce(rel, cloud, a.shapes, a.shapes_sha256, lane, src, a.source_key, sid,
                       None if a.overrides is None else (a.overrides, a.overrides_sha256), a.out)
    print(json.dumps({"summary": doc["summary"], "sha256": sha}))


if __name__ == "__main__":
    sys.exit(main())
