"""BRG-2 sidecar: read-only adapters for the delivered Bergen / Rotterdam bridge facts, the BRG-1 fixture evaluation,
the Dutch inventory size estimate, and the writer (DESIGN_BRG2 section 2).

Run (light, single thread):
  OMP_NUM_THREADS=1 nice -n 19 <venv python> -I -B -m compiler.real.bridges.real --out <data>/out/brg2
Inputs are never modified; releases, scene hooks and products are untouched. Output JSON is canonical (sorted keys);
it contains no wall-clock time, so a repeat run on the same inputs is byte-identical.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import shapely
from shapely import wkt as shp_wkt
from shapely.geometry import shape as shp_shape

from . import clearance as clr
from .density import from_counts, gate
from .facts import fact, lic, unknown
from .group import length_band, record_for_group, refline_groups, span_band
from .params import PARAMS, PARAMS_VERSION
from .record import validate_brg2
from .structure_type import classify
from .supports import solve

DATA = Path(os.environ.get("O3E_DATA", "/home/tecnagamer/open3dearth-data"))
REPO = Path(__file__).resolve().parents[3]
FIX = REPO / "compiler" / "tests" / "fixtures_brg1"
RWS = DATA / "raw" / "rws-kunstwerken-brg2"


def _sha(p):
    return "sha256:" + hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _jload(p):
    return json.loads(Path(p).read_bytes())


def latest_release(region, need_key):
    """Newest release (manifest mtime) whose scene report carries `need_key` (deterministic for fixed files)."""
    best = None
    for m in glob.glob(str(DATA / "out" / "*" / region / "build" / "releases" / "*" / "manifest.json")):
        rep = (_jload(m).get("scene") or {}).get("report") or {}
        if need_key in rep:
            k = (os.path.getmtime(m), m)
            best = max(best, k) if best else k
    return Path(best[1]) if best else None




# ============================================================================================================ BERGEN
def nvdb_objects(p=None):
    p = Path(p) if p is not None else DATA / "raw" / "nvdb" / "bergen_slice1" / "vegobjekter_60_bru.json"
    prov = _jload(str(p) + ".provenance.json")
    out = []
    for o in _jload(p)["objekter"]:
        md = o.get("metadata", {})
        if md.get("sluttdato") not in (None, ""):
            continue
        props = {e["navn"]: e.get("verdi") for e in o.get("egenskaper", []) if e.get("verdi") is not None}
        g = shp_wkt.loads(o["geometri"]["wkt"])
        out.append({"id": str(o["id"]), "props": props, "line2d_length_m": round(float(shapely.length(g)), 3),
                    "version": "NVDB Les API v4 live; vegobjekt versjon %s startdato %s" % (md.get("versjon"),
                                                                                           md.get("startdato"))})
    rp = str(p.relative_to(DATA)) if DATA in p.parents else p.name
    return sorted(out, key=lambda r: int(r["id"])), prov, {"path": rp, "sha256": _sha(p)}


def release_windows(piers, key, Lc, n, S):
    """Forbidden support-centre windows from the release's own failed placements (DESIGN_BRG2 section 8)."""
    slack = max(0.0, (S - Lc / n) / 2.0)
    m = int(slack / 0.5)
    out = []
    for r in piers:
        if r.get("bridge") == key and "k" in r and r["status"] != "placed":
            s0 = r["k"] * Lc / n
            out.append((round(s0 - 0.5 * m, 3), round(s0 + 0.5 * m, 3), "release:%s (k=%d, last-try reason)" % (
                r["status"], r["k"])))
    return out


def nvdb_facts(o, prov):
    """NVDB Bru object -> (inventory items, properties) with per-fact NLOD licence metadata."""
    p, key = o["props"], o["id"]

    def L(tr):
        return lic("no.nvdb.vegobjekter.60", key, prov["retrieval_time_utc"], o["version"], "NLOD-2.0",
                   "publisher-wide NVDB grant (VERIFY-1); dataset version pin unverified", tr)
    inv = [{"system": "nvdb", "field": "Byggverkstype", "value": p.get("Byggverkstype"), "record_id": key,
            "licence": L("mapped_code")}] if p.get("Byggverkstype") else []
    props = {}
    for name, field in (("deck_width_m", "Bredde"), ("total_length_m", "Lengde"), ("longest_span_m", "Lengste spenn"),
                        ("material", "Materialtype"), ("built_year", "Byggeår")):
        props[name] = (fact(p[field], "measured", "nvdb:%s %s" % (key, field), L("as_published")) if field in p
                       else unknown("no NVDB %s" % field))
    return inv, props


NVDB_CLEARANCE_REASON = ("no NVDB clearance type confirmed (VERIFY-1: type ids unverified); crossed features not "
                         "computed in this sidecar")


def bergen():
    objs, prov, src = nvdb_objects()
    man_p = latest_release("bergen", "piers")
    man = _jload(man_p)
    rel_lics = sorted({i.get("licence_id") for i in man.get("inputs", []) if i.get("licence_id")})
    records, rows = bergen_records(objs, prov, man["scene"]["report"], rel_lics,
                                   {"release_manifest_sha256": _sha(man_p)})
    meta = {"nvdb": src, "release_manifest": str(man_p.relative_to(DATA)), "release_manifest_sha256": _sha(man_p),
            "release_id": man_p.parent.name}
    return records, rows, meta


def bergen_records(objs, prov, rep, rel_lics, release_extra):
    """Core of bergen() (INT-3: also called in-compile with the compile's own scene report). release_extra is
    merged into every record's extra (the sidecar puts the release manifest digest there, the compile the scene
    digest)."""
    piers = rep["piers"]
    emitted = {b[0]: b[1] for b in rep["structures"]["bridges_emitted"]}
    not_emitted = {b[0]: b[2] for b in rep["structures"]["bridges_not_emitted"]}
    cb = {r["bridge"]: r for r in piers if r["status"] == "count_basis"}
    single = {r["bridge"]: r for r in piers if r["status"] == "single_span"}
    records, rows = [], []
    for o in objs:
        p, key = o["props"], o["id"]
        L_nvdb, S = p.get("Lengde"), p.get("Lengste spenn")
        inv, props = nvdb_facts(o, prov)
        sol_b, Lc, deck_s = None, None, None
        row = {"nvdb_id": key, "name": p.get("Navn"), "byggverkstype": p.get("Byggverkstype"),
               "nvdb_lengde_m": L_nvdb, "nvdb_lengste_spenn_m": S}
        if key in emitted:
            Lc = cb[key]["centreline_length_mm"] / 1000.0 if key in cb else (
                single[key]["span_mm"] / 1000.0 if key in single else o["line2d_length_m"])
            row["release_centreline_m"] = Lc
            deck_s = (0.0, Lc)
            if key in cb:
                n = cb[key]["n_spans_min"]
                fb = release_windows(piers, key, Lc, n, S)
                sol_b = solve(0.0, Lc, total_length_band=length_band(L_nvdb) if L_nvdb else None,
                              longest_span_band=span_band(S) if S else None, forbidden=fb) if fb else None
                row["release"] = {"n_spans_min_derived": n, "candidates": cb[key]["candidates"],
                                  "placed": sum(1 for r in piers if r.get("bridge") == key and r["status"] == "placed"),
                                  "placed_s_m": [round(r["k"] * Lc / n + r["shift_mm"] / 1000.0, 3) for r in piers
                                                 if r.get("bridge") == key and r["status"] == "placed"],
                                  "failed_windows": [list(w) for w in fb]}
            elif key in single:
                row["release"] = {"n_spans_min_derived": 1, "placed": 0}
        else:
            row["release"] = {"not_emitted": not_emitted.get(key)}
        sl = lic("open3dearth.brg2.support-dp", key, "-", PARAMS_VERSION, "LOCAL-DERIVED",
                 "derived from the NVDB facts of this record", "derived_inference", derived_from=["NLOD-2.0"])
        rec, sol_a = record_for_group(
            "brg2:no.nvdb.bru:%s" % key, "nvdb:%s" % key, deck_s, 1, inventory=inv, density=None,
            total_length_m=L_nvdb, longest_span_m=S, clearance_records=[clr.record(reason=NVDB_CLEARANCE_REASON)],
            properties=props, support_licence=sl,
            form="multi_span_viaduct" if (Lc and S and Lc > 2 * S) else "unknown", length_source="nvdb:%s Lengde" % key,
            extra={"name": p.get("Navn"), **release_extra,
                   "supports_with_release_blocking": sol_b,
                   "supports_with_release_blocking_note": "conditional_on_untested_free_stations; windows are the "
                                                          "release's failed equal-spacing tries; licence classes of "
                                                          "the release inputs: %s" % rel_lics})
        row["structure_type"] = rec["structure_type"]
        records.append(rec)
        row.update(_sol_row("solver", sol_a))
        if sol_b:
            row.update(_sol_row("solver_blocked", sol_b))
            if row["release"].get("placed_s_m") and sol_b.get("status") == "solved":
                row["release_piers_inside_blocked_solver_intervals"] = _inside(row["release"]["placed_s_m"], sol_b)
        if sol_a and sol_a.get("status") == "solved" and row["release"].get("placed_s_m"):
            row["release_piers_inside_solver_intervals"] = _inside(row["release"]["placed_s_m"], sol_a)
        row["quality_level"] = rec["quality_level"]
        row["conflicts"] = [c["property"] for c in rec["conflicts"]]
        rows.append(row)
    return records, rows


def ref2_groups():
    """Every ACCEPTED REF-2 reference-line group -> a BRG-2 record through the same generic path."""
    objs, prov, _ = nvdb_objects()
    by_id = {o["id"]: o for o in objs}
    out_recs, rows, metas = [], [], []
    for region in ("bergen", "rotterdam"):
        hits = sorted(glob.glob(str(DATA / "out" / "ref2" / region / "build" / "releases" / "*" / "manifest.json")))
        if not hits:
            continue
        man_p = Path(hits[0])
        rl = _jload(man_p)["scene"]["report"]["refline"]
        metas.append({"region": region, "manifest": str(man_p.relative_to(DATA)), "sha256": _sha(man_p),
                      "release_id": man_p.parent.name, "accepted": len(rl.get("groups", [])),
                      "rejected": len(rl.get("rejected", [])), "skipped": len(rl.get("skipped", []))})
        for g in refline_groups(rl):
            bru = [c.split(":")[1] for c in g["chain"] if str(c).startswith("bru:")]
            o = by_id.get(bru[0]) if bru else None
            inv, props = nvdb_facts(o, prov) if o else ([], {})
            p = o["props"] if o else {}
            rec, sol = record_for_group("brg2:refline:%s" % g["site"], g["road_id"], g["deck_s"], 1, inventory=inv,
                                        total_length_m=p.get("Lengde"), longest_span_m=p.get("Lengste spenn"),
                                        clearance_records=[clr.record(reason=NVDB_CLEARANCE_REASON)],
                                        properties=props, length_source="nvdb Lengde",
                                        extra={"refline_chain": g["chain"], "ref2_release_id": man_p.parent.name})
            out_recs.append(rec)
            row = {"site": g["site"], "region": region, "deck_s": list(g["deck_s"]),
                   "structure_type": rec["structure_type"], "quality_level": rec["quality_level"],
                   "conflicts": [c["property"] for c in rec["conflicts"]]}
            row.update(_sol_row("solver", sol))
            rows.append(row)
    return out_recs, rows, metas


def _sol_row(prefix, sol):
    if not sol:
        return {prefix: None}
    d = {"status": sol["status"]}
    if sol["status"] == "solved":
        sup = sol["supports"]
        d.update(K_best=sol["K_best"], K_near_optimal=sol["K_near_optimal"], spans_best_m=sol["spans_best_m"],
                 supports_known=sum(s["basis"] != "unknown" for s in sup), supports_unknown=sum(
                     s["basis"] == "unknown" for s in sup),
                 interval_width_m=[s["width_m"] for s in sup], complete=sol["supports_complete"],
                 margin=sol.get("margin_to_material_alternative"))
    return {prefix: d}


def _inside(xs, sol):
    """release pier stations vs solver intervals: for each placed pier, is it inside ANY support interval?"""
    iv = [s["interval"] for s in sol["supports"]]
    return [any(a - 1e-6 <= x <= b + 1e-6 for a, b in iv) for x in xs]


# ========================================================================================================= ROTTERDAM
def _current(props):
    return props.get("eind_registratie") in (None, "") and props.get("termination_date") in (None, "")


def _s_extent(axis, geom):
    pts = shapely.get_coordinates(geom)
    s = shapely.line_locate_point(axis, shapely.points(pts))
    return float(s.min()), float(s.max())


def _coverage(intervals, s0, s1):
    iv = sorted((max(a, s0), min(b, s1)) for a, b in intervals if b > s0 and a < s1)
    tot, cur = 0.0, None
    for a, b in iv:
        if cur is None or a > cur[1]:
            if cur:
                tot += cur[1] - cur[0]
            cur = [a, b]
        else:
            cur[1] = max(cur[1], b)
    if cur:
        tot += cur[1] - cur[0]
    return tot / (s1 - s0) if s1 > s0 else 0.0


def rotterdam(dfp=None, bgtp=None, garp=..., use_gar=True):
    """INT-3: paths are parameters (in-compile: the region's declared inputs); garp=None or use_gar=False -> no GAR
    evidence (type / movable from GAR stay absent, recorded in meta)."""
    dfp = Path(dfp) if dfp is not None else DATA / "derived" / "pointcloud" / "rotterdam_slice1" / "deck_fits.json"
    df = _jload(dfp)
    dfprov = _jload(str(dfp) + ".provenance.json") if Path(str(dfp) + ".provenance.json").is_file() else {}
    bgtp = Path(bgtp) if bgtp is not None else DATA / "raw" / "bgt" / "rotterdam_slice1" / "overbruggingsdeel.geojson"
    bgt = _jload(bgtp)
    bprov = _jload(str(bgtp) + ".provenance.json")
    if garp is ...:
        garp = RWS / "rotterdam-slice1-gar-kunstwerk_vlak" / "items.json"
    if garp is None or not use_gar:
        garp, gar, gprov = None, {"features": []}, {"retrieval_time_utc": "-"}
    else:
        gar = _jload(garp)
        gprov = _jload(str(garp) + ".provenance.json")
    piers = [f for f in bgt["features"] if f["properties"].get("type_overbruggingsdeel") == "pijler"
             and _current(f["properties"])]
    decks = [f for f in bgt["features"] if f["properties"].get("type_overbruggingsdeel") == "dek"
             and _current(f["properties"])]
    bl = lambda fid, tr: lic("nl.bgt.overbruggingsdeel", fid, bprov.get("retrieval_time_utc", "?"),  # noqa: E731
                             bprov.get("source_version", "PDOK BGT OGC API (as acquired)"), "CC0-1.0",
                             "PDOK BGT service licence field (VERIFY-1)", tr)
    gl = lambda fid, tr: lic("nl.rws.gar.kunstwerk_vlak", fid, gprov["retrieval_time_utc"],  # noqa: E731
                             "RWS GAR OGC API Features (live; data.overheid modified 2026-11-28)", "CC0-1.0",
                             "data.overheid.nl 80494 kunstwerk vlakken (PUBLISHED 2026-12-04)", tr)
    records, rows = [], []
    for g in df["decks"]:
        if not any(m["source_id"] == "nl.bgt.overbruggingsdeel" for m in g["members"]):
            continue
        axis = shapely.LineString(np.asarray(g["axis_mm"], float) / 1000.0)
        st = g["stats"]
        if g.get("a_mm"):
            s0 = g["s0_mm"] / 1000.0
            s1 = s0 + g["h_mm"] / 1000.0 * (len(g["a_mm"]) - 1)
        else:
            s0, s1 = 0.0, float(axis.length)
        dens = from_counts(st.get("n_points_deck", 0), st.get("polygon_area_m2"),
                           method="count_over_area (PC-1 class-26 points inside the BGT deck polygons)")
        band = shapely.buffer(axis, 20.0, cap_style="flat")
        ev, pier_ids = [], []
        for f in sorted(piers, key=lambda f: f["properties"]["lokaal_id"]):
            geom = shp_shape(f["geometry"])
            if not band.intersects(geom):
                continue
            a, b = _s_extent(axis, geom)
            if b < s0 or a > s1:
                continue
            ev.append({"kind": "mapped_footprint", "s_lo": round(a, 3), "s_hi": round(b, 3),
                       "id": "bgt:" + f["properties"]["lokaal_id"]})
            pier_ids.append(f["properties"]["lokaal_id"])
        # movable / type evidence: GAR part polygons and BGT deck parts, with coverage of the carried s-range
        inv, gar_rows = [], {}
        for f in gar["features"]:
            geom = shp_shape(f["geometry"])
            if not band.intersects(geom):
                continue
            t = f["properties"].get("type")
            a, b = _s_extent(axis, shapely.intersection(geom, band))
            gar_rows.setdefault(t, []).append((a, b, f["properties"].get("naam"), f.get("id")))
        for t, lst in sorted(gar_rows.items()):
            cov = _coverage([(a, b) for a, b, _, _ in lst], s0, s1)
            inv.append({"system": "rws_gar", "field": "type", "value": t, "record_id": ",".join(sorted({
                str(x[3]) for x in lst}))[:120], "scope": "part", "coverage": round(cov, 4),
                "licence": gl("%d parts" % len(lst), "mapped_code")})
        mov = [(f, _s_extent(axis, shapely.intersection(shp_shape(f["geometry"]), band))) for f in decks
               if f["properties"].get("overbrugging_is_beweegbaar") not in (None, "")
               and band.intersects(shp_shape(f["geometry"]))]
        for val in sorted({str(f["properties"]["overbrugging_is_beweegbaar"]).lower() for f, _ in mov}):
            lst = [(e, f) for f, e in mov if str(f["properties"]["overbrugging_is_beweegbaar"]).lower() == val]
            inv.append({"system": "bgt", "field": "overbrugging_is_beweegbaar", "value": val,
                        "record_id": ",".join(sorted(f["properties"]["lokaal_id"] for _, f in lst)), "scope": "part",
                        "coverage": round(_coverage([e for e, _ in lst], s0, s1), 4),
                        "licence": bl("parts", "mapped_code")})
        sl = lic("open3dearth.brg2.support-dp", g["group_id"], "-", PARAMS_VERSION, "LOCAL-DERIVED",
                 "derived from BGT pijler footprints projected on the PC-1 axis", "derived_inference",
                 derived_from=["CC0-1.0"])
        reason = ("navigation clearance would need RWS FIS (dataset licence unresolved, BRG-DR2/VERIFY-1); "
                  "deck underside / thickness unobserved, so no structural clearance")
        cl = [clr.record(reason=reason)]
        nwb = g["axis_source"].split(":")[1] if g["axis_source"].startswith("nwb:") else None
        carried = g["status"] in ("fitted", "poor_fit")
        props = {"deck_top_profile": fact("PC-1 %s" % g["group_id"], "measured", "AHN4 class 26 via PC-1 deck fit",
                                          lic("nl.ahn4.laz+pc1", g["group_id"], dfprov.get("retrieval_time_utc", "-"),
                                              df.get("code_digest", "pc1"), "LOCAL-DERIVED",
                                              "PC-1 fit of AHN4 points", "derived_geometry",
                                              derived_from=["CC0-1.0"]))
                 if carried else unknown("PC-1 %s" % g["status"])}
        rec, sol = record_for_group(
            "brg2:nl.pc1:%s" % g["group_id"], ("nwb:%s" % nwb) if nwb else "pc1:%s" % g["group_id"],
            (s0, s1) if carried else None, g["level"], inventory=inv, density=dens, evidence=ev,
            clearance_records=cl, properties=props, support_licence=sl,
            extra={"deck_fits_sha256": _sha(dfp), "bgt_pier_ids": pier_ids, "gar_types": {t: len(v) for t, v in sorted(gar_rows.items())},
                           "inventory_items": [{k: v for k, v in i.items() if k != "licence"} for i in inv]})
        records.append(rec)
        row = {"group_id": g["group_id"], "pc1_status": g["status"], "level": g["level"],
               "deck_s": [round(s0, 3), round(s1, 3)], "density_pts_m2": dens["effective_pts_m2"],
               "density_gate": rec["brg2"]["density_gate"]["gate"], "bgt_piers_projected": len(ev),
               "structure_type": rec["structure_type"], "movable": rec["movable"],
               "movable_trace": [t for t in rec["brg2"]["type_decision"]["trace"] if "movable" in t],
               "gar_types": {t: len(v) for t, v in sorted(gar_rows.items())},
               "inventory_coverage": {"%s:%s" % (i["system"], i["value"]): i["coverage"] for i in inv},
               "quality_level": rec["quality_level"]}
        row.update(_sol_row("solver", sol))
        rows.append(row)
    rel = lambda q: str(q.relative_to(DATA)) if DATA in q.parents else q.name          # noqa: E731
    meta = {"deck_fits": {"path": rel(dfp), "sha256": _sha(dfp)},
            "bgt_overbruggingsdeel": {"path": rel(bgtp), "sha256": _sha(bgtp)},
            "rws_gar_kunstwerk_vlak": ({"path": rel(garp), "sha256": _sha(garp)} if garp is not None else
                                       {"absent": "not declared (no terms-registry record for nl.rws.gar)"})}
    return records, rows, meta


# ========================================================================================================= FIXTURES
SIG_POINTS = 200          # synthetic summaries: declared sufficient support; the fixtures test the RULE, not observability


def fixture_signature(fx):
    """Synthesize an above-deck signature summary from the fixture's design members (SYNTHETIC, labelled)."""
    rd = fx.get("roads", [{}])[0]
    deck_z = max(rd.get("profile", {}).get("v", [0.0]) or [0.0])
    sig = {"towers": [], "catenaries": [], "stay_families": [], "ribs": [], "lattice": None}
    roles = {}
    for e in fx.get("elements", []):
        roles.setdefault(e["role"], []).append(e)
    for e in roles.get("pylon", []):
        sig["towers"].append({"height_above_deck_m": e["z1"] - deck_z, "n_points": SIG_POINTS, "residual_m": 0.1})
    for e in roles.get("arch_rib", []):
        xy = np.asarray(e["poly"], float)
        sig["ribs"].append({"rise_m": e["z1"] - e["z0"], "length_m": float(np.ptp(xy[:, 0])), "n_points": SIG_POINTS,
                            "residual_m": 0.1, "height_above_deck_m": e["z1"] - deck_z})
    if roles.get("truss_chord"):
        sig["lattice"] = {"panels": len(roles.get("truss_diagonal", [])), "diagonals": bool(roles.get("truss_diagonal")),
                          "chords": len(roles["truss_chord"]), "continues_beyond_deck_m": 0.0}
    return sig


def fixtures():
    rows = []
    for p in sorted(FIX.glob("*.json")):
        fx = _jload(p)
        rec = fx["record"]
        inv = []
        src = rec.get("structure_type_source") or ""
        if "Byggverkstype" in src:
            inv.append({"system": "nvdb", "field": "Byggverkstype", "value": src.split("Byggverkstype ")[1],
                        "record_id": src.split(" ")[0], "licence": lic("no.nvdb.vegobjekter.60", src.split(" ")[0],
                                                                        "fixture", "brg1-fixture@1", "NLOD-2.0",
                                                                        "fixture copy of NVDB", "mapped_code")})
        if fx.get("nvdb", {}).get("viaduct", {}).get("type"):
            v = fx["nvdb"]["viaduct"]
            inv.append({"system": "nvdb", "field": "Byggverkstype", "value": v["type"], "record_id": str(v["id"]),
                        "licence": lic("no.nvdb.vegobjekter.60", v["id"], "fixture", "brg1-fixture@1", "NLOD-2.0",
                                       "fixture copy of NVDB", "mapped_code")})
        sig = fixture_signature(fx) if fx.get("elements") else None
        by_density = {}
        for d in (None, 3.0, 6.0, 10.0):
            dg = gate(None if d is None else {"effective_pts_m2": d})
            dec = classify(inv, sig, dg, signature_source="synthetic-signature(fixture members)")
            by_density["none" if d is None else "%g" % d] = {"type": dec["structure_type"], "hint": dec["hint"]}
        row = {"fixture": p.stem, "brg1_type": rec["structure_type"], "brg1_type_basis": rec.get("structure_type_basis"),
               "brg2_type_by_density": by_density}
        # supports
        sp = rec.get("properties", {})
        spans = (sp.get("span_lengths_m") or {}).get("value")
        sol_bands = sol_ev = None
        carried = rec.get("carried") or [{}]
        if spans:
            L = float(sum(spans))
            kw = dict(total_length_band=length_band(L), span_count_band=(len(spans), len(spans)),
                      longest_span_band=span_band(max(spans)))
            sol_bands = solve(0.0, L, **kw)
            ev = [{"kind": "vertical_return", "s": float(s), "tol": 1.0, "stable": True, "id": "fixture-pier@%g" % s}
                  for s in (sp.get("support_positions_s_m") or {}).get("value") or []]
            sol_ev = solve(0.0, L, evidence=ev, **kw)
        elif p.stem.startswith("real_bergen"):
            a = fx["nvdb"].get("attrs") or {}
            L = a.get("Lengde") or fx["nvdb"].get("viaduct", {}).get("length")
            S = a.get("Lengste spenn")
            if S is None and fx["nvdb"].get("viaduct"):          # fixture lacks it: take the raw NVDB object
                S = next((o["props"].get("Lengste spenn") for o in nvdb_objects()[0]
                          if o["id"] == str(fx["nvdb"]["viaduct"]["id"])), None)
            if L:
                sol_bands = solve(0.0, float(L), total_length_band=length_band(L),
                                  longest_span_band=span_band(S) if S else None)
        else:
            fb = []
            for u in fx.get("under", []):
                xy = np.asarray(u["poly"], float)
                if u["class"] in ("rail", "road", "water"):
                    fb.append((float(xy[:, 0].min()), float(xy[:, 0].max()), "crossed %s %s" % (u["class"], u["id"])))
            sr = carried[0].get("s_range")
            if sr:
                sol_bands = solve(float(sr[0]), float(sr[1]), forbidden=fb)
        row.update(_sol_row("solver_bands", sol_bands))
        if sol_ev:
            row.update(_sol_row("solver_bands_plus_returns", sol_ev))
            row["solver_bands_plus_returns"]["bases"] = [s["basis"] for s in sol_ev["supports"]]
        if sol_bands and sol_bands.get("status") == "solved":
            row["solver_bands"]["lexicographic_pick_s"] = [s["procedural_candidate_s"] for s in sol_bands["supports"]]
        # clearance: a requirement is not a clearance
        cls = []
        for x in rec.get("crossed", []):
            rq = x.get("required_clearance_m", {})
            c = clr.record(value_m=rq.get("value"), kind="navigation_reference" if "channel" in str(x.get("id"))
                           else "structural", basis=rq.get("basis", "unknown"), source=rq.get("source"),
                           crossed_id=x.get("id"))
            cls.append({"crossed": x.get("id"), "violations": clr.check(c)})
        row["clearance_as_record"] = cls
        rows.append(row)
    return rows


# ============================================================================================ DUTCH INVENTORY ESTIMATE
def dutch_estimate():
    probe = RWS / "probe"
    out = {"service": {
        "gar": "https://geo.rijkswaterstaat.nl/services/ogc/gdr/geografische_areaalregistratie/ogc/features/v1",
        "weggeg_rws": "https://geo.rijkswaterstaat.nl/services/ogc/gdr/weggeg/ogc/features/v1",
        "weggeg_pdok": "https://api.pdok.nl/rws/weggegevens/ogc/v1 (only wegvak_max_snelheden, wegvak_rijstroken)"},
        "licence": {"gar_kunstwerk": "CC0-1.0 PUBLISHED (data.overheid.nl 80494 vlakken / 82917 lijnen, 2026-12-04)",
                    "gar_kunstwerkdeel": "UNVERIFIED (catalogue record not read)",
                    "weggeg_rws_host": "UNVERIFIED on the RWS host; CC0 verified for the PDOK WEGGEG publication only"},
        "layers": []}
    for c, fn, slice_dir in (("kunstwerk_vlak", "gar_kunstwerk_vlak.items2.json", "rotterdam-slice1-gar-kunstwerk_vlak"),
                             ("kunstwerkdeel_vlak", "gar_kunstwerkdeel_vlak.items2.json",
                              "rotterdam-slice1-gar-kunstwerkdeel_vlak"),
                             ("kunstwerk_lijn", "gar_kunstwerk_lijn.items2.json", None)):
        n_nl = _jload(probe / fn).get("numberMatched")
        row = {"layer": c, "features_nl": n_nl}
        if slice_dir:
            pv = _jload(RWS / slice_dir / "items.json.provenance.json")
            bpf = pv["bytes"] / max(pv["features"], 1)
            row.update(slice_features=pv["features"], slice_bytes=pv["bytes"], bytes_per_feature=round(bpf),
                       nl_bytes_estimate=int(n_nl * bpf), nl_mb_estimate=round(n_nl * bpf / 1e6, 1))
        else:
            s = probe / fn
            d = _jload(s)
            bpf = s.stat().st_size / max(len(d.get("features", [])), 1)
            row.update(bytes_per_feature_sample=round(bpf), nl_mb_estimate=round(n_nl * bpf / 1e6, 1),
                       note="sample of 2 features (includes collection envelope): coarse")
        out["layers"].append(row)
    for c in ("kunstoverweg_kenmerk", "kunstinweg_kenmerk"):
        d = _jload(RWS / "meta-weggeg" / ("%s.items1.json" % c))
        s = (RWS / "meta-weggeg" / ("%s.items1.json" % c)).stat().st_size
        bpf = s / max(len(d.get("features", [])), 1)
        out["layers"].append({"layer": "weggeg." + c, "features_nl": d.get("numberMatched"),
                              "slice_features": len(_jload(RWS / ("rotterdam-slice1-" + c) / "items.json")["features"]),
                              "bytes_per_feature_sample": round(bpf),
                              "nl_mb_estimate": round(d.get("numberMatched", 0) * bpf / 1e6, 1)})
    out["method"] = ("ESTIMATE: Rotterdam-slice (1 km2) GeoJSON (EPSG:28992) bytes per feature x national "
                     "numberMatched; geometry complexity varies by region, treat as +-2x. Per-area scaling of a dense "
                     "city slice is not used.")
    return out


# ============================================================================================================ WRITER
def summarize(berg_rows, rot_rows, fx_rows, b_recs, r_recs):
    def cnt(rows, key):
        return sum(1 for r in rows if (r.get(key) or {}).get("status") == "solved")
    unk_sup = sum((r.get("solver") or {}).get("supports_unknown", 0) for r in berg_rows)
    kn_sup = sum((r.get("solver") or {}).get("supports_known", 0) for r in berg_rows)
    der = sum((r.get("release") or {}).get("n_spans_min_derived", 1) - 1 for r in berg_rows
              if "n_spans_min_derived" in (r.get("release") or {}))
    placed = sum((r.get("release") or {}).get("placed", 0) for r in berg_rows)
    kb = sum(r["solver"]["K_best"] - 1 for r in berg_rows if (r.get("solver") or {}).get("status") == "solved")
    kbb = sum((r.get("solver_blocked") or r.get("solver") or {}).get("K_best", 1) - 1 for r in berg_rows
              if (r.get("solver_blocked") or r.get("solver") or {}).get("status") == "solved")
    fx_unknown = {d: sum(1 for r in fx_rows if r["brg2_type_by_density"][d]["type"] == "unknown")
                  for d in ("none", "3", "6", "10")}
    return {
        "bergen": {"records": len(b_recs), "type_unknown": sum(r["structure_type"] == "unknown" for r in b_recs),
                   "solver_solved": cnt(berg_rows, "solver"),
                   "solver_status": sorted({(r.get("solver") or {}).get("status", "not_a_deck") for r in berg_rows}),
                   "interior_supports_solver_best": kb, "interior_supports_solver_best_with_release_blocking": kbb,
                   "interior_supports_release_derived_min": der, "release_placed": placed,
                   "solver_supports_known": kn_sup, "solver_supports_unknown": unk_sup,
                   "levels": sorted({r["quality_level"] for r in b_recs})},
        "rotterdam": {"records": len(r_recs), "type_unknown": sum(r["structure_type"] == "unknown" for r in r_recs),
                      "movable_unknown": sum(r["movable"] == "unknown" for r in r_recs),
                      "levels": sorted({r["quality_level"] for r in r_recs})},
        "fixtures": {"n": len(fx_rows), "type_unknown_by_density": fx_unknown,
                     "brg1_types_not_unknown": sum(1 for r in fx_rows if r["brg1_type"] != "unknown")},
    }


def run(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    b_recs, b_rows, b_meta = bergen()
    r_recs, r_rows, r_meta = rotterdam()
    g_recs, g_rows, g_meta = ref2_groups()
    fx_rows = fixtures()
    viol = {r["structure_id"]: validate_brg2(r) for r in b_recs + r_recs + g_recs}
    doc = {"schema": "brg2-sidecar@1", "params_version": PARAMS_VERSION, "params": PARAMS,
           "inputs": {"bergen": b_meta, "rotterdam": r_meta, "ref2": g_meta},
           "ref2_groups": {"records": g_recs, "evaluation": g_rows},
           "bergen": {"records": b_recs, "evaluation": b_rows},
           "rotterdam": {"records": r_recs, "evaluation": r_rows},
           "fixtures": fx_rows, "dutch_inventory": dutch_estimate(),
           "validation": {k: v for k, v in sorted(viol.items())},
           "summary": summarize(b_rows, r_rows, fx_rows, b_recs, r_recs)}
    blob = json.dumps(doc, sort_keys=True, indent=1, ensure_ascii=False, default=float).encode()
    (out_dir / "brg2_bridges.json").write_bytes(blob)
    return doc, hashlib.sha256(blob).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DATA / "out" / "brg2"))
    a = ap.parse_args()
    doc, h = run(a.out)
    print(json.dumps(doc["summary"], sort_keys=True, indent=1, ensure_ascii=False))
    print("validation violations:", sum(len(v) for v in doc["validation"].values()))
    print("sha256", h)


if __name__ == "__main__":
    main()
