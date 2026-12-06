"""INT-3: bridge structure records as a RELEASE product, bridges.json (o3e.bridge_records v1; DESIGN_INT3.md).

Called by pipeline_real AFTER the exact ownership gate with the delivered features and the scene report of the same
compile. Records come from the ONE BRG-2 path (bridges.group.record_for_group via real.bergen_records /
real.rotterdam; REF-2 group features attach to their NVDB Bru record): types, supports, clearance and licences are decided there, never here. This module
adds what a release needs: stable record identity, attachment of each record to the delivered physical features by
part (deck / support / abutment / approach / deck_surface), evidence class, licence summary, and a deterministic
encoding.

Encoding: BRG-2 records carry metric floats; the product is sorted-key JSON with floats rounded to 1e-6 (no NaN/inf),
UTF-8, no whitespace. decode() re-encodes and requires identical bytes (canonical form), fails closed on unknown
schema/version, duplicate record IDs and malformed parts."""
from __future__ import annotations

import json
import math
from pathlib import Path

from ... import canon
from .. import code_closure as CC
from .params import PARAMS_VERSION
from .record import validate_brg2

SCHEMA = "o3e.bridge_records"
SCHEMA_VERSION = 1
RELEASE_VERSION = "o3e-bridge-records-release@1"
PART_ROLES = {"bridge_structure": "deck", "bridge_pier": "support", "bridge_abutment": "abutment",
              "deck_surface": "deck_surface", "road": "carried_road", "structure": "structure"}
BRIDGE_CLASSES = frozenset(PART_ROLES)


class BridgeRecordsFormatError(ValueError):
    pass


def code_digest() -> str:
    """Import closure of the bridges package inside `compiler` (INT-3b F6: includes shared modules such as geodesy)."""
    return canon.digest_obj({"version": RELEASE_VERSION, "params": PARAMS_VERSION,
                             "closure": CC.closure_digest(sorted(Path(__file__).resolve().parent.glob("*.py")))})


def options(region: dict):
    o = (region.get("derived_products") or {}).get("bridge_records")
    if not o:
        return None
    if not isinstance(o, dict) or o.get("enabled") is not True:
        raise ValueError("derived_products.bridge_records must be an object with enabled: true")
    unknown = set(o) - {"enabled", "inputs"}
    if unknown:
        raise ValueError(f"derived_products.bridge_records: unknown options {sorted(unknown)}")
    return {}


def enabled(region: dict) -> bool:
    return options(region) is not None


def input_specs(region: dict) -> dict:
    o = (region.get("derived_products") or {}).get("bridge_records") or {}
    names = ("nvdb_bru",) if region.get("profile", "nl") == "no" else ("deck_fits", "bgt_overbruggingsdeel")
    specs = {n: region["inputs"][n] for n in names if n in region["inputs"]}
    for n, s in sorted((o.get("inputs") or {}).items()):
        if n in specs or n in region["inputs"]:
            raise ValueError(f"derived input {n} collides with a scene input name")
        specs[n] = s
    return specs


def _round(o):
    if isinstance(o, float):
        if not math.isfinite(o):
            raise BridgeRecordsFormatError(f"non-finite value {o!r}")
        r = round(o, 6)
        return 0.0 if r == 0 else r
    if isinstance(o, dict):
        return {str(k): _round(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_round(v) for v in o]
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):          # numpy scalar
        return _round(o.item())
    return o


def dumps(doc) -> bytes:
    return json.dumps(_round(doc), sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def _index(features):
    by = {}
    for f in features:
        for sid, k in f["external_keys"]:
            by.setdefault(sid, []).append((k, f))
    return by


def _parts(record_id, matches):
    out, seen = [], set()
    for (sid, key, f) in sorted(matches, key=lambda x: (x[2]["feature_id"], x[0], x[1])):
        if f["feature_id"] in seen or f["class"] not in BRIDGE_CLASSES:
            continue
        seen.add(f["feature_id"])
        role = PART_ROLES[f["class"]]
        out.append({"part_id": f"{record_id}/{role}/{sid}:{key}", "role": role, "feature_id": f["feature_id"],
                    "class": f["class"], "source_key": [sid, key]})
    return sorted(out, key=lambda p: p["part_id"])


def _no(region, paths, features, report, frame_record=None):
    from . import real
    objs, prov, _src = real.nvdb_objects(paths["nvdb_bru"])
    rel_lics = sorted({"NLOD-2.0"})
    recs, _rows = real.bergen_records(objs, prov, report, rel_lics, {"scene_report": "this release (in-compile)"})
    idx = _index(features)
    out = []
    for rec in recs:
        key = rec["structure_id"].split(":")[-1]
        m = [("no.nvdb.bru", k, f) for k, f in idx.get("no.nvdb.bru", [])
             if k == key or k.startswith(key + "#") or k.startswith(f"bru{key}#refline-")]
        out.append((rec, _parts(rec["structure_id"], m), "observed (NVDB Bru vegobjekt %s)" % key))
    # accepted REF-2 groups: their delivered features (deck, abutments, carried approach roads keyed bru<id>#refline-*)
    # are parts of the NVDB Bru record above. ONE record per physical structure: the BRG-2 sidecar's separate
    # brg2:refline:<site> record would describe the same deck twice (each delivered feature is a part of <= 1 record).
    sites = {g["site"]: g for g in (report.get("refline") or {}).get("groups", [])}
    for rec, _parts_, _e in out:
        site = "bru" + rec["structure_id"].split(":")[-1]
        if site in sites:
            rec["brg2"]["refline_group"] = {"site": site, "chain": sites[site].get("properties", {}).get("chain", [])}
    return out


def _nl(region, paths, features, report, frame_record):
    from . import real
    recs, _rows, _meta = real.rotterdam(paths["deck_fits"], paths["bgt_overbruggingsdeel"],
                                        paths.get("rws_gar_kunstwerk_vlak"), use_gar="rws_gar_kunstwerk_vlak" in paths)
    df = json.loads(Path(paths["deck_fits"]).read_bytes())
    groups = {g["group_id"]: g for g in df["decks"]}
    idx = _index(features)
    out = []
    for rec in recs:
        gid = rec["structure_id"].split(":", 2)[-1]
        g = groups.get(gid, {})
        mem = {(m["source_id"], m["key"]) for m in g.get("members", [])}
        mem |= {("nl.bgt.overbruggingsdeel", pid) for pid in rec["brg2"].get("bgt_pier_ids", [])}
        m = [(sid, k, f) for (sid, key) in sorted(mem) for k, f in idx.get(sid, [])
             if k == key or k.startswith(key + "#")]
        out.append((rec, _parts(rec["structure_id"], m), "observed (BGT overbruggingsdeel members of PC-1 %s)" % gid))
    # ONE record per delivered feature: BRG-2 projects BGT piers within a 20 m band of each PC-1 axis, so a pier between
    # two decks can be evidence for both. As a PART it goes to the record whose deck axis is nearest to the feature's
    # plan centroid (ties: smaller record_id); the other record keeps the pier as solver evidence only, declared.
    import numpy as np
    import shapely
    owners = {}
    for rec, parts, _e in out:
        for p in parts:
            owners.setdefault(p["feature_id"], []).append(rec["structure_id"])
    shared = {f: rs for f, rs in owners.items() if len(rs) > 1}
    if shared:
        byf = {f["feature_id"]: f for f in features}
        conv = _region_to_enu(region, frame_record)
        for fid, rs in sorted(shared.items()):
            c = conv["centroid"](byf[fid])
            dist = []
            for rid in rs:
                g = groups.get(rid.split(":", 2)[-1], {})
                ax = conv["axis"](g)
                dist.append((float(shapely.distance(ax, shapely.points(c))) if ax is not None else np.inf, rid))
            keep = min(dist)[1]
            for rec, parts, _e in out:
                if rec["structure_id"] in rs and rec["structure_id"] != keep:
                    parts[:] = [p for p in parts if p["feature_id"] != fid]
                    rec["brg2"].setdefault("parts_assigned_elsewhere", []).append(
                        {"feature_id": fid, "record": keep, "rule": "nearest deck axis to the feature centroid"})
    return out


def _region_to_enu(region, frame_record):
    """Plan helpers in the release ENU frame: feature centroid and a PC-1 deck axis (RD mm -> ENU via the region's
    converter)."""
    import numpy as np
    import shapely
    from ..geodesy import converter_for_region
    from ...coordinates import LocalFrame
    conv = converter_for_region(region)
    frame = LocalFrame.from_record(frame_record)

    def centroid(f):
        v = frame.ecef_q_to_local(np.asarray(f["positions_q"], np.int64).reshape(-1, 3))
        return v[:, :2].mean(0)

    def axis(g):
        a = np.asarray(g.get("axis_mm") or [], float).reshape(-1, 2) / 1000.0
        if len(a) < 2:
            return None
        e = frame.ecef_q_to_local(conv.to_ecef_q(np.c_[a, np.zeros(len(a))]))[:, :2]
        return shapely.linestrings(e)
    return {"centroid": centroid, "axis": axis}


def build(region: dict, paths: dict, features: list, report: dict, features_digest: str, scene_digest: str,
          frame_record: dict, sources: list) -> bytes:
    rows = (_no if region.get("profile", "nl") == "no" else _nl)(region, paths, features, report, frame_record)
    records = []
    for rec, parts, existence in rows:
        probs = validate_brg2(rec)
        if probs:
            raise BridgeRecordsFormatError(f"{rec['structure_id']}: BRG-2 record invalid: {probs[:3]}")
        r = dict(rec)
        r["record_id"] = rec["structure_id"]
        r["physical_parts"] = parts
        moved = rec["brg2"].get("parts_assigned_elsewhere")
        r["attachment"] = ("delivered features matched by source identity (external key == record source key or "
                           "<key>#part)") if parts else (
            "none: its matched features are parts of %s (nearest deck axis)" % sorted({m["record"] for m in moved})
            if moved else "none: no delivered feature carries this structure's source key")
        r["evidence_class"] = "observed"
        r["existence_evidence"] = existence
        r["licence_summary"] = rec["brg2"]["licence_summary"]      # BRG-2's own per-fact summary (one authority)
        records.append(r)
    ids = [r["record_id"] for r in records]
    if len(set(ids)) != len(ids):
        raise BridgeRecordsFormatError("duplicate record_id")
    records.sort(key=lambda r: r["record_id"])
    doc = {"schema": SCHEMA, "schema_version": SCHEMA_VERSION, "builder": RELEASE_VERSION,
           "params_version": PARAMS_VERSION, "frame": canon.digest_obj(frame_record),
           "inputs": {"features.arrow": features_digest, "scene": scene_digest}, "sources": sources,
           "content_class": "SEMANTIC_RECORD (no geometry; not an ownership claim)",
           "records": records,
           "report": {"records": len(records), "with_parts": sum(1 for r in records if r["physical_parts"]),
                      "parts": sum(len(r["physical_parts"]) for r in records),
                      "quality_levels": _count(r["quality_level"] for r in records),
                      "structure_types": _count(r["structure_type"] for r in records)}}
    data = dumps(doc)
    decode(data)
    return data


def _count(it):
    out = {}
    for v in it:
        out[str(v)] = out.get(str(v), 0) + 1
    return out


def _shape(doc) -> list:
    """Structural validation BEFORE any semantic check (INT-3b F2): returns problems, never raises."""
    bad = []
    if not isinstance(doc.get("frame"), str):
        bad.append("frame is not a string")
    inp = doc.get("inputs")
    if not (isinstance(inp, dict) and all(isinstance(v, str) for v in inp.values())):
        bad.append("inputs is not an object of strings")
    if not isinstance(doc.get("sources", []), list):
        bad.append("sources is not a list")
    recs = doc.get("records")
    if not isinstance(recs, list):
        return bad + ["records missing or not a list"]
    for r in recs:
        if not isinstance(r, dict):
            bad.append("record is not an object")
            continue
        rid = r.get("record_id")
        for k in ("record_id", "structure_id", "evidence_class", "attachment", "structure_type",
                  "structure_type_basis", "quality_level"):
            if not isinstance(r.get(k), str):
                bad.append(f"{rid}: {k} missing or not a string")
        if not (isinstance(r.get("licence_summary"), dict) and isinstance(r["licence_summary"].get("class"), str)):
            bad.append(f"{rid}: licence_summary missing, not an object or without class")
        parts = r.get("physical_parts")
        if not isinstance(parts, list):
            bad.append(f"{rid}: physical_parts is not a list")
            continue
        for p in parts:
            if not (isinstance(p, dict) and all(isinstance(p.get(k), str) for k in ("part_id", "role", "feature_id",
                                                                                     "class"))
                    and isinstance(p.get("source_key"), list) and len(p["source_key"]) == 2
                    and all(isinstance(x, str) for x in p["source_key"])):
                bad.append(f"{rid}: malformed part {p!r}"[:160])
    return bad


def decode(data: bytes) -> dict:
    """Fail closed on unknown schema/version, wrong field types (structural check first), duplicate ids, malformed
    parts. Raises only BridgeRecordsFormatError."""
    try:
        doc = json.loads(data)
    except ValueError as e:
        raise BridgeRecordsFormatError(f"not JSON: {e}") from e
    if not isinstance(doc, dict):
        raise BridgeRecordsFormatError("document is not an object")
    if doc.get("schema") != SCHEMA or doc.get("schema_version") != SCHEMA_VERSION:
        raise BridgeRecordsFormatError(f"unknown schema {doc.get('schema')!r} v{doc.get('schema_version')!r}")
    if dumps(doc) != data:
        raise BridgeRecordsFormatError("not canonical bytes")
    bad = _shape(doc)
    if bad:
        raise BridgeRecordsFormatError("malformed product: " + "; ".join(bad[:5]))
    seen = set()
    for r in doc["records"]:
        if r["record_id"] in seen or r["record_id"] != r["structure_id"]:
            raise BridgeRecordsFormatError(f"duplicate / inconsistent record_id {r['record_id']}")
        seen.add(r["record_id"])
        for p in r["physical_parts"]:
            if p["role"] not in PART_ROLES.values() or not p["part_id"].startswith(r["record_id"] + "/"):
                raise BridgeRecordsFormatError(f"{r['record_id']}: malformed part {p}")
    return doc
