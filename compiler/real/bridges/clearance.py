"""Clearance records (DESIGN_BRG2 I4 / section 6).

A clearance value is only meaningful with its KIND, its REFERENCE level and the VERTICAL DATUM:
  structural            geometric distance underside -> crossed surface (road / rail top / water surface)
  signed                posted (regulatory) free height on a sign
  navigation_reference  fairway clearance relative to a named reference water level (e.g. NAP, MHW, kanaalpeil)
  dynamic               live (RIS-type) clearance at an observation time; never a static record value
"""
from __future__ import annotations

from .facts import BASES, check_licence

KINDS = ("structural", "signed", "navigation_reference", "dynamic")
SURFACES = ("road_surface", "rail_top", "water_surface", "terrain")


def record(value_m=None, kind=None, basis="unknown", source=None, licence=None, crossed_id=None,
           reference_level_name=None, reference_level_elevation_m=None, vertical_datum=None, observation_time=None,
           accuracy_m=None, reason=None):
    r = {"crossed_id": crossed_id, "value_m": value_m, "kind": kind, "basis": basis, "source": source,
         "licence": licence, "reference_level_name": reference_level_name,
         "reference_level_elevation_m": reference_level_elevation_m, "vertical_datum": vertical_datum,
         "observation_time": observation_time, "accuracy_m": accuracy_m,
         "static_use_allowed": kind != "dynamic"}
    if reason:
        r["reason"] = reason
    return r


def check(r, where="clearance"):
    """-> list of violations (empty = valid)."""
    v = []
    if r.get("basis") not in BASES:
        v.append(f"C0 {where}: basis {r.get('basis')!r}")
    if (r.get("basis") == "unknown") != (r.get("value_m") is None):
        v.append(f"C1 {where}: unknown <=> value null violated")
    if r.get("value_m") is None:
        return v
    k = r.get("kind")
    if k not in KINDS:
        return v + [f"C2 {where}: kind {k!r} not in {KINDS}"]
    if not r.get("source"):
        v.append(f"C3 {where}: value without source")
    v += check_licence(r.get("licence"), where)
    if r.get("basis") == "procedural":
        v.append(f"C4 {where}: a clearance value may not be procedural (a requirement is not a clearance)")
    if k == "structural":
        if r.get("reference_level_name") not in SURFACES:
            v.append(f"C5 {where}: structural clearance needs the crossed reference surface")
        if not r.get("vertical_datum"):
            v.append(f"C5 {where}: structural clearance without vertical datum")
        if r.get("reference_level_name") == "water_surface" and (
                r.get("reference_level_elevation_m") is None or not r.get("observation_time")):
            v.append(f"C6 {where}: clearance over water needs the water elevation and its observation time "
                     f"(else use navigation_reference with a named level)")
    elif k == "navigation_reference":
        if not r.get("reference_level_name") or not r.get("vertical_datum"):
            v.append(f"C7 {where}: navigation clearance needs a named reference level and a datum")
    elif k == "signed":
        if r.get("vertical_datum") not in (None, "posted_sign"):
            v.append(f"C8 {where}: signed clearance is a posted value (datum 'posted_sign')")
    elif k == "dynamic":
        if not r.get("observation_time") or r.get("accuracy_m") is None:
            v.append(f"C9 {where}: dynamic clearance needs observation time and accuracy")
        if r.get("static_use_allowed"):
            v.append(f"C9 {where}: dynamic clearance flagged for static use")
    return v


def static_minimum(records):
    """Smallest clearance usable as a static record value (dynamic / unknown / invalid excluded)."""
    ok = [r for r in records if r.get("value_m") is not None and r.get("static_use_allowed") and not check(r)]
    return min(ok, key=lambda r: (r["value_m"], str(r.get("crossed_id")))) if ok else None
