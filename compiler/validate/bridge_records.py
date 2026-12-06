"""BRIDGE_RECORDS (INT-3): judges the delivered bridges.json of a release (compiler/real/DESIGN_INT3.md).

Absent and not enabled -> bridge_records_product NOT_CHECKED (OPTIONAL_PRODUCT_ABSENT, report.py); enabled-but-absent
or present-but-not-enabled -> FAIL. Subchecks:
  schema      canonical decode (unknown schema/version, duplicate IDs, malformed parts fail) + the BRG-2 record validator
              (bridges.record.validate_brg2: fact bases, licences, support/clearance claims, levels) on every record
  binding     product frame == manifest frame; inputs['features.arrow'] == manifest features digest; inputs['scene'] ==
              manifest scene digest
  attachment  every part names an existing delivered feature whose class matches the part and is a bridge class, and
              whose external keys contain the part's source key; a feature is a part of at most ONE record; a record
              without parts says why ('none: ...')
  evidence    evidence_class in observed|inferred|procedural; structure_type 'unknown' iff its basis is unknown; quality
              level in L0|L1|L2; licence_summary present (redistribution class reported, not gated)"""
from __future__ import annotations

import collections
from pathlib import Path

from ..real.bridges.record import validate_brg2
from ..real.bridges.release import PART_ROLES, BridgeRecordsFormatError, decode as bridges_decode
from .markings import product_state
from .report import FAIL, PASS, finding, sub

CHECK_ID = "bridge_records"
CHECK_VERSION = "o3e-validate-bridge-records@1"
POLICY_FIELDS = ()
PRODUCT = "bridges.json"


def run(scene, policy):
    enabled, present, early = product_state(scene, PRODUCT, "bridge_records")
    if early is not None:
        return [early]
    rel = Path(scene.meta["release_dir"])
    subs = [sub("bridge_records_product", PASS, measured={"bytes": (rel / PRODUCT).stat().st_size})]
    try:
        doc = bridges_decode((rel / PRODUCT).read_bytes())
    except (BridgeRecordsFormatError, ValueError, KeyError, TypeError, AttributeError) as e:
        return subs + [sub("bridge_records_schema", FAIL, findings=[finding([], problem=str(e))])]
    sf = []
    for r in doc["records"]:
        try:
            probs = validate_brg2(r)
        except Exception as e:                   # noqa: BLE001 - a record the BRG-2 validator cannot read is a FAIL
            probs = [f"BRG-2 validator aborted: {type(e).__name__}: {e}"]
        for p in probs:
            sf.append(finding([], record=r["record_id"], problem=str(p)))
    subs.append(sub("bridge_records_schema", FAIL if sf else PASS, findings=sf,
                    measured={"records": len(doc["records"])}))
    bf = []
    if doc["frame"] != scene.meta.get("frame_digest"):
        bf.append(finding([], problem="frame differs from manifest"))
    feat_name = scene.meta.get("feature_product", "features.arrow")
    if doc["inputs"].get("features.arrow") != (scene.meta.get("digests") or {}).get(feat_name):
        bf.append(finding([], problem="records derived from another features product"))
    if doc["inputs"].get("scene") != scene.meta.get("scene_digest"):
        bf.append(finding([], problem="records derived from another scene report"))
    subs.append(sub("bridge_records_binding", FAIL if bf else PASS, findings=bf))
    fid_idx = {f: i for i, f in enumerate(scene.fids)}
    owner = collections.defaultdict(list)
    af = []
    for r in doc["records"]:
        if not r["physical_parts"] and not str(r["attachment"]).startswith("none:"):
            af.append(finding([], record=r["record_id"], problem="no parts and no reason"))
        for p in r["physical_parts"]:
            i = fid_idx.get(p["feature_id"])
            if i is None:
                af.append(finding([p["feature_id"]], record=r["record_id"], problem="part feature not delivered"))
                continue
            c = str(scene.cls[i])
            if c != p["class"] or PART_ROLES.get(c) != p["role"]:
                af.append(finding([p["feature_id"]], record=r["record_id"], problem=f"class/role mismatch {c}/{p['role']}"))
            if list(p["source_key"]) not in [list(k) for k in scene.ext[i]]:
                af.append(finding([p["feature_id"]], record=r["record_id"], problem="source key not on the feature"))
            owner[p["feature_id"]].append(r["record_id"])
    af += [finding([f], records=rs, problem="feature is a part of several records") for f, rs in sorted(owner.items())
           if len(rs) > 1]
    subs.append(sub("bridge_records_attachment", FAIL if af else PASS, findings=af,
                    measured={"parts": sum(len(r["physical_parts"]) for r in doc["records"]),
                              "records_with_parts": sum(1 for r in doc["records"] if r["physical_parts"]),
                              "features_attached": len(owner)}))
    ef = []
    for r in doc["records"]:
        if r["evidence_class"] not in ("observed", "inferred", "procedural"):
            ef.append(finding([], record=r["record_id"], problem=f"evidence_class {r['evidence_class']!r}"))
        if (r["structure_type"] == "unknown") != (r["structure_type_basis"] == "unknown"):
            ef.append(finding([], record=r["record_id"], problem="structure_type / basis disagree"))
        if r["quality_level"] not in ("L0", "L1", "L2"):
            ef.append(finding([], record=r["record_id"], problem=f"quality_level {r['quality_level']!r}"))
        if not isinstance(r.get("licence_summary"), dict) or "class" not in r["licence_summary"]:
            ef.append(finding([], record=r["record_id"], problem="licence_summary missing"))
    subs.append(sub("bridge_records_evidence", FAIL if ef else PASS, findings=ef,
                    measured={"quality_levels": dict(collections.Counter(r["quality_level"] for r in doc["records"])),
                              "structure_types": dict(collections.Counter(r["structure_type"] for r in doc["records"])),
                              "redistribution": dict(collections.Counter(r["licence_summary"].get("class")
                                                                         for r in doc["records"]))}))
    return subs
