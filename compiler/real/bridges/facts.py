"""Per-fact provenance and licence metadata (DESIGN_BRG2 I5).

A fact is the BRG-1 property dict {value, basis, source} plus `licence` = {source_dataset, source_record_id,
retrieved_at, source_version, licence_id, licence_scope, transformation}. Licence classes come from the register
below; the register states what the PUBLISHER grant implies for redistribution, it is not legal advice.
"""
from __future__ import annotations

BASES = ("measured", "inferred", "procedural", "unknown")
LICENCE_FIELDS = ("source_dataset", "source_record_id", "retrieved_at", "source_version", "licence_id",
                  "licence_scope", "transformation")
TRANSFORMATIONS = ("as_published", "unit_converted", "mapped_code", "derived_geometry", "derived_inference",
                   "procedural_rule")

# licence_id -> (redistribution class, evidence label). Classes: open | attribution | share_alike | blocked.
LICENCES = {
    "CC0-1.0": ("open", "PUBLISHED (BGT/NWB/AHN4 VERIFY-1; RWS GAR kunstwerk data.overheid.nl 2026-12-04)"),
    "PDM-1.0": ("open", "PUBLISHED (BAG v2, VERIFY-1)"),
    "NLOD-2.0": ("attribution", "PUBLISHED (NVDB publisher-wide grant, VERIFY-1; version pin unverified)"),
    "CC-BY-4.0": ("attribution", "PUBLISHED where stated per dataset"),
    "ODbL-1.0": ("share_alike", "PUBLISHED (OSM)"),
    "LOCAL-DERIVED": ("inherits", "derived locally; inherits the classes of its inputs (listed in derived_from)"),
    "PROJECT-RULE": ("open", "a project rule/parameter, no third-party data"),
    "UNVERIFIED": ("blocked", "no publisher grant located"),
}


def lic(source_dataset, source_record_id, retrieved_at, source_version, licence_id, licence_scope, transformation,
        derived_from=None):
    d = {"source_dataset": source_dataset, "source_record_id": str(source_record_id), "retrieved_at": retrieved_at,
         "source_version": source_version, "licence_id": licence_id, "licence_scope": licence_scope,
         "transformation": transformation}
    if derived_from:
        d["derived_from"] = sorted(derived_from)
    return d


RULE_LIC = lic("open3dearth.brg2", "-", "-", "brg2-params@1", "PROJECT-RULE", "project rule", "procedural_rule")


def fact(value, basis, source=None, licence=None, **extra):
    """Build a fact. unknown <=> value None is enforced by check_fact, not silently repaired here."""
    f = {"value": value, "basis": basis}
    if source is not None:
        f["source"] = source
    if licence is not None:
        f["licence"] = licence
    f.update(extra)
    return f


def unknown(reason=None):
    return fact(None, "unknown", **({"reason": reason} if reason else {}))


def check_licence(d, where):
    v = []
    if not isinstance(d, dict):
        return [f"L1 {where}: licence metadata missing"]
    for k in LICENCE_FIELDS:
        if d.get(k) in (None, ""):
            v.append(f"L1 {where}: licence field {k} missing")
    if d.get("licence_id") not in LICENCES:
        v.append(f"L2 {where}: licence_id {d.get('licence_id')!r} not in the register")
    if d.get("transformation") not in TRANSFORMATIONS:
        v.append(f"L3 {where}: transformation {d.get('transformation')!r}")
    if d.get("licence_id") == "LOCAL-DERIVED" and not d.get("derived_from"):
        v.append(f"L4 {where}: LOCAL-DERIVED without derived_from")
    for x in d.get("derived_from") or []:
        if x not in LICENCES or x == "LOCAL-DERIVED":
            v.append(f"L4 {where}: derived_from {x!r} not a primary licence")
    return v


def check_fact(f, where):
    """-> list of violations (empty = valid)."""
    if not isinstance(f, dict) or "value" not in f or "basis" not in f:
        return [f"F0 {where}: not a fact"]
    v = []
    if f["basis"] not in BASES:
        v.append(f"F1 {where}: basis {f['basis']!r}")
    if (f["basis"] == "unknown") != (f["value"] is None):
        v.append(f"F2 {where}: unknown <=> value null violated")
    if f["basis"] != "unknown":
        if not f.get("source"):
            v.append(f"F3 {where}: basis {f['basis']} without source")
        v += check_licence(f.get("licence"), where)
    return v


def redistribution_class(licence_ids):
    """Most restrictive class over the given licence ids (blocked > share_alike > attribution > open)."""
    order = {"open": 0, "attribution": 1, "share_alike": 2, "blocked": 3}
    worst = "open"
    for i in licence_ids:
        c = LICENCES.get(i, ("blocked",))[0]
        if c == "inherits":
            continue
        if order[c] > order[worst]:
            worst = c
    return worst


def licence_summary(facts_iter):
    """facts_iter: iterable of (where, fact). -> {class, licences, attribution, blocking[]}."""
    ids, blocking = set(), []
    for where, f in facts_iter:
        if not isinstance(f, dict) or f.get("basis", "unknown") == "unknown":
            continue
        L = f.get("licence") or {}
        lid = L.get("licence_id", "UNVERIFIED")
        ids.add(lid)
        for x in L.get("derived_from") or []:
            ids.add(x)
        if LICENCES.get(lid, ("blocked",))[0] == "blocked":
            blocking.append(where)
    return {"class": redistribution_class(ids), "licences": sorted(ids), "blocking_facts": sorted(blocking),
            "redistributable": not blocking}
