"""Generic entry point: a BRG-2 record for ANY reference-line group (DESIGN_BRG2 section 2).

A "group" is one carried road (a REF-1/REF-2 reference line, an NVDB centreline, an NWB chain, a PC-1 axis ...) with a
deck s-range on it. Everything else is optional evidence. The same path serves Bergen (NVDB), Rotterdam (BGT/PC-1/GAR)
and the REF-2 refline groups, so a new region only needs an adapter that fills these arguments.

record_for_group(structure_id, road_id, deck_s, level, ...) -> (record, support_solution)
"""
from __future__ import annotations

import re

from . import clearance as clr
from .density import gate
from .facts import lic, unknown
from .params import PARAMS, PARAMS_VERSION
from .record import build
from .structure_type import classify
from .supports import solve


def length_band(L):
    d = max(PARAMS["length_band_abs_m"], PARAMS["length_band_rel"] * L)
    return (round(L - d, 3), round(L + d, 3))


def span_band(S):
    return (round(S - PARAMS["longest_span_band_lo_m"], 3), round(S + PARAMS["longest_span_band_hi_m"], 3))


def record_for_group(structure_id, road_id, deck_s, level, inventory=(), density=None, signatures=None,
                     total_length_m=None, span_count=None, longest_span_m=None, evidence=(), forbidden=(),
                     clearance_records=None, properties=None, support_licence=None, form="unknown", carries="road",
                     conflicts=(), extra=None, length_source="inventory"):
    """deck_s: (s0, s1) on the carried road's own station axis, or None when the structure carries no road in the
    release (culvert, portal lid, retaining wall: record at L0, type still decided). Inventory values are raw numbers;
    bands are built here from the versioned params, never by the adapter."""
    dg = gate(density)
    dec = classify(list(inventory), signatures, dg)
    conflicts = list(conflicts)
    sol = None
    carried = []
    if deck_s is not None:
        s0, s1 = float(deck_s[0]), float(deck_s[1])
        carried = [{"road_id": road_id, "s_range": [round(s0, 3), round(s1, 3)], "level": level}]
        Lg = s1 - s0
        if total_length_m:
            hb = length_band(total_length_m)
            if abs(total_length_m - Lg) > (hb[1] - total_length_m) + PARAMS["abutment_tol_m"]:
                conflicts.append({"property": "total_length_m",
                                  "sources": ["%s total length=%.2f" % (length_source, total_length_m),
                                              "%s deck s-range length=%.3f" % (road_id, Lg)],
                                  "resolution": "both kept; the deck s-range is the measured extent, the inventory "
                                                "length band is a soft solver cost"})
        sol = solve(s0, s1, total_length_band=length_band(total_length_m) if total_length_m else None,
                    span_count_band=(span_count, span_count) if span_count else None,
                    longest_span_band=span_band(longest_span_m) if longest_span_m else None,
                    evidence=evidence, forbidden=forbidden)
    if support_licence is None:
        support_licence = lic("open3dearth.brg2.support-dp", structure_id, "-", PARAMS_VERSION, "PROJECT-RULE",
                              "solver output without third-party inputs", "derived_inference")
    cl = list(clearance_records) if clearance_records else [clr.record(reason="no clearance source")]
    ex = dict(extra or {})
    ex["conflicts"] = conflicts
    rec = build(structure_id, carried, dec, density, dg, sol, cl, dict(properties or {}), form=form, carries=carries,
                support_licence=support_licence, extra=ex)
    return rec, sol


_DECK = re.compile(r"#refline-deck-(\d+)$")
_NEXT = re.compile(r"#refline-approach-(\d+)$")       # abutment features sit INSIDE the deck s-range


def refline_groups(refline_report):
    """Accepted REF-2 groups -> [{site, chain, road_id, deck_s}] (deck s-range from the deck feature's station and the
    next approach station on the same reference line; stations are the REF-2 feature-name millimetres)."""
    out = []
    for g in refline_report.get("groups", []):
        feats = g.get("features", [])
        decks = sorted(int(m.group(1)) for f in feats for m in [_DECK.search(f)] if m)
        nxt = sorted(int(m.group(1)) for f in feats for m in [_NEXT.search(f)] if m)
        if not decks:
            continue
        s0 = decks[0]
        after = [s for s in nxt if s > decks[-1]]
        s1 = after[0] if after else g.get("length_mm")
        out.append({"site": g.get("site"), "chain": g.get("properties", {}).get("chain", []),
                    "road_id": "refline:%s" % g.get("site"), "deck_s": (s0 / 1000.0, s1 / 1000.0),
                    "group_length_m": (g.get("length_mm") or 0) / 1000.0})
    return out


__all__ = ["record_for_group", "refline_groups", "length_band", "span_band", "unknown"]
