"""MARK-1 product: markings.json (o3e.markings v1), a DERIVED, versioned, VISUAL-ONLY product.

Why not features.arrow: a painted line is coplanar with the road it lies on; as a feature surface it would be a second
owner of the same plan area (exact ownership gate: DOUBLE_OWNERSHIP) and would put decoration into collision. Markings
therefore reference the road features they lie on (support_features) and the road key they are authored on, and are
rebuilt from the lane table + surface; they are never an authority for the road surface itself.

Per marking: semantic record (type, slot, s-range, width, pattern with phase anchored at s = 0 of road_key, colour,
material, content class, rule, per-property evidence) + authoring geometry in (s, t) integer mm (authoritative for the
marking) + draped runs as int offsets from the frame origin in ECEF quanta (derived; exact frame of the release).
Canonical JSON (compiler.canon): sorted keys, integers only, no floats; same inputs -> same bytes."""
from __future__ import annotations

import numpy as np

from ... import canon
from ...coordinates import LocalFrame
from . import conventions

SCHEMA = "o3e.markings"
SCHEMA_VERSION = 1                 # prototype sidecars (MARK-1/2)
RELEASE_SCHEMA_VERSION = 2         # INT-3 release product: v1 + attachment / evidence / sub-feature identity fields
VERSIONS = (1, 2)
BUILDER = "o3e-markings@1"
V2_ROW_KEYS = {"evidence_class", "value_status", "values_verified", "surface_keys", "attachment_rule"}
V2_DOC_KEYS = {"sources", "road_states", "value_policy"}
EVIDENCE_CLASSES = ("observed", "inferred", "procedural")
ROW_KEYS = {"marking_id", "type", "geometry_kind", "road_key", "slot", "s0_mm", "s1_mm", "width_mm", "colour_class",
            "material_class", "retroreflective", "content_class", "rule", "evidence", "pieces", "support_features"}


class MarkingsFormatError(ValueError):
    pass


def encode(markings: list, frame_record: dict, lane_tables: list, zones: list, inputs: dict, report: dict,
           reference_lines: dict, schema_version: int = SCHEMA_VERSION, extra: dict = None) -> bytes:
    """markings: generator dicts whose pieces carry 's','t' (m) and 'runs' [(k,3) ENU array, fids].
    reference_lines: {road_key: (k,3) ENU polyline of t = 0 (1 m step)}: lets a checker re-project draped geometry."""
    frame = LocalFrame.from_record(frame_record)
    origin = np.asarray(frame_record["origin_q"], np.int64)
    rows = []
    for m in sorted(markings, key=lambda m: m["marking_id"]):
        r = {k: v for k, v in m.items() if k != "pieces"}
        pcs, sup = [], set()
        for p in m["pieces"]:
            st = np.c_[np.round(np.asarray(p["s"]) * 1000), np.round(np.asarray(p["t"]) * 1000)].astype(np.int64)
            runs, run_sf = [], []
            for (P, fids) in p.get("runs", []):
                q = frame.local_to_ecef_q(np.asarray(P, float)) - origin
                if q.size and int(np.abs(q).max()) >= 2 ** 31:
                    raise MarkingsFormatError(f"{m['marking_id']}: position outside the frame extent")
                runs.append([int(v) for v in q.ravel()])
                sup.update(str(f) for f in fids)
                run_sf.append(sorted({str(f) for f in fids}))
            pc = {"s0_mm": int(p["s0_mm"]), "s1_mm": int(p["s1_mm"]), "clipped": bool(p.get("clipped", False)),
                  "st_mm": [int(v) for v in st.ravel()], "runs_q": runs}
            if p.get("closed"):
                pc["closed"] = True
            if schema_version >= 2:            # sub-feature identity + the physical surface each run sits on
                pc["part_id"] = f"{m['marking_id']}/p{int(p['s0_mm'])}"
                pc["run_surface_features"] = run_sf
            pcs.append(pc)
        r["pieces"] = pcs
        r["support_features"] = sorted(sup | {str(f) for f in m.get("support_features", ())})   # + declared carrier set
        for k in ("separates",):
            if k in r:
                r[k] = [x if x is None else str(x) for x in r[k]]
        rows.append(r)
    ids = [r["marking_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise MarkingsFormatError("duplicate marking_id")
    if schema_version not in VERSIONS:
        raise MarkingsFormatError(f"unknown schema version {schema_version}")
    doc = {"schema": SCHEMA, "schema_version": schema_version, "builder": BUILDER,
           "frame": canon.digest_obj(frame_record), "frame_record": frame_record,
           "content_class": "VISUAL_ONLY",
           "conventions": {"version": conventions.VERSION, "digest": conventions.digest()},
           "coordinates": {"st_mm": "flat [s, t] integer mm; s = arc length along road_key reference line from its "
                                    "origin, t positive left of +s",
                           "runs_q": "flat [x, y, z] int offsets from frame origin_q, ECEF quanta 2^-17 m; draped on "
                                     "the support features' delivered triangles"},
           "inputs": inputs, "lane_tables": sorted(lane_tables, key=lambda t: t["road_key"]),
           "junction_zones": zones, "markings": rows, "report": report,
           "reference_lines": {k: [int(v) for v in (frame.local_to_ecef_q(np.asarray(P, float)) - origin).ravel()]
                               for k, P in sorted(reference_lines.items())}}
    if extra:
        clash = set(extra) & set(doc)
        if clash:
            raise MarkingsFormatError(f"extra keys collide with the document: {sorted(clash)}")
        doc.update(extra)
    return canon.canonical_bytes(doc)


def decode(data: bytes) -> dict:
    """Fail closed on unknown schema/version, missing keys, duplicate IDs, non-integer coordinates."""
    import json
    try:
        doc = json.loads(data)
    except ValueError as e:
        raise MarkingsFormatError(f"not JSON: {e}") from e
    if doc.get("schema") != SCHEMA or doc.get("schema_version") not in VERSIONS:
        raise MarkingsFormatError(f"unknown schema {doc.get('schema')!r} v{doc.get('schema_version')!r}")
    if canon.canonical_bytes(doc) != data:
        raise MarkingsFormatError("not canonical bytes")
    v2 = doc["schema_version"] >= 2
    if v2 and V2_DOC_KEYS - set(doc):
        raise MarkingsFormatError(f"v2 document missing {sorted(V2_DOC_KEYS - set(doc))}")
    seen = set()
    for r in doc["markings"]:
        miss = (ROW_KEYS | (V2_ROW_KEYS if v2 else set())) - set(r)
        if miss:
            raise MarkingsFormatError(f"{r.get('marking_id')}: missing {sorted(miss)}")
        if r["marking_id"] in seen:
            raise MarkingsFormatError(f"duplicate marking_id {r['marking_id']}")
        seen.add(r["marking_id"])
        if r["content_class"] != "VISUAL_ONLY":
            raise MarkingsFormatError(f"{r['marking_id']}: content_class {r['content_class']!r}")
        if v2 and r["evidence_class"] not in EVIDENCE_CLASSES:
            raise MarkingsFormatError(f"{r['marking_id']}: evidence_class {r['evidence_class']!r}")
        for p in r["pieces"]:
            if len(p["st_mm"]) % 2 or any(len(q) % 3 for q in p["runs_q"]):
                raise MarkingsFormatError(f"{r['marking_id']}: bad coordinate arity")
            if v2 and (p.get("part_id") != f"{r['marking_id']}/p{p['s0_mm']}"
                       or len(p.get("run_surface_features", [])) != len(p["runs_q"])):
                raise MarkingsFormatError(f"{r['marking_id']}: piece identity / run surface binding malformed")
    return doc


def runs_enu(doc: dict, piece: dict):
    frame = LocalFrame.from_record(doc["frame_record"])
    origin = np.asarray(doc["frame_record"]["origin_q"], np.int64)
    return [frame.ecef_q_to_local(np.asarray(q, np.int64).reshape(-1, 3) + origin) for q in piece["runs_q"]]
