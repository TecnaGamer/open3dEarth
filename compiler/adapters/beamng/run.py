"""CLI: build (and check) the DEMO-2 BeamNG package, or check an existing one.

  <venv python> -I -B compiler/adapters/beamng/run.py build --release <release dir> --out <data>/out/demo2 \
      [--route compiler/adapters/beamng/routes/rotterdam_demo2.json] [--materials <data>/raw/materials] \
      [--replacements <data>/out/demo4/index.json] [--ortho <data>/raw/ortho_rotterdam] [--trees] [--street <spec.json>]
      [--facades [STYLE_SET]] [--facade-observations <obs.json> [--facade-observations-open-only]]
      [--furniture <spec.json>] [--building-shapes <shapes.json> [--building-shapes-sha256 <hex>]] [--daylight] [--road-look [STYLE]] [--no-zip]
      [--drop-trees all|unconfirmed [--tree-evidence <evidence.json>]] [--waterfront <spec.json>] [--level NAME]
  Another place (FELLS-1): pass --route (e.g. routes/fellspoint_fells1.json, OSM way keys) and --level explicitly.
  <venv python> -I -B compiler/adapters/beamng/run.py check --package <out>/package --route <out>/route.json
  <venv python> -I -B compiler/adapters/beamng/run.py check --zip <out>/<level>.zip [--level NAME]   (FELLS-8: the zip
      name, its one folder and every path inside name the same level id; exit 1 otherwise)
"""
import argparse
import json
import time
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[2]), str(HERE.parent)]      # repo root (compiler.*) and compiler/adapters (beamng)

from beamng import build as B  # noqa: E402
from beamng import check as CK  # noqa: E402


def exit_code(report) -> int:
    """0: good. 2: broken references. 3: the build changed geometry (so the lane was checked) and the route failed:
    something in the vehicle envelope, or a gap or step under the wheels. The package and reports are still written."""
    rep = report["check"]
    if not rep["references_ok"]:
        return 2
    route = rep.get("route", {})
    return 3 if "obstruction" in route and not route["pass"] else 0


def _write_timing(out_dir, level, wall_s, cpu_s, with_zip):
    """Run time of the compile step (not the checks). Kept OUTSIDE the output directory, in a sibling file, so build
    outputs stay byte-identical between runs; the time is a property of the run, not of the world."""
    out = Path(out_dir)
    rec = {"level": level, "wall_seconds": round(wall_s, 1), "cpu_seconds": round(cpu_s, 1), "zip_written": with_zip,
           "note": "compile step only (B.build); drive-path check run separately; wall time depends on machine load"}
    (out.parent / f"{out.name}.build_timing.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"build time: {wall_s:.1f} s wall, {cpu_s:.1f} s cpu (recorded next to the output directory)")


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--release", required=True)
    b.add_argument("--out", required=True)
    b.add_argument("--route", default=str(HERE / "routes" / "rotterdam_demo2.json"))
    b.add_argument("--materials", default=None)
    b.add_argument("--replacements", default=None)
    b.add_argument("--ortho", default=None, help="opt-in (DEMO-6): aerial photo root with manifest.json + tiles")
    b.add_argument("--ortho-roofs-only", action="store_true", help="with --ortho: no photo on the ground (blurry from a car)")
    b.add_argument("--trees", action="store_true",
                   help="opt-in (DEMO-7): procedural leaf-card trees (INVENTED appearance) at the released trees")
    b.add_argument("--street", default=None, metavar="SPEC_JSON",
                   help="opt-in (DEMO-9): tram rails, contact wires, pollarded trees from the open-data/observation "
                        "spec file (kind o3e-street-details@1)")
    b.add_argument("--facades", nargs="?", const="temperate_brick", default=None, metavar="STYLE_SET",
                   help="opt-in (DEMO-10): generated facades (INVENTED appearance) on buildings without a photo "
                        "mesh; optional style set (temperate_brick, rendered, midatlantic_rowhouse)")
    b.add_argument("--furniture", default=None, metavar="SPEC_JSON",
                   help="opt-in (DEMO-13): street furniture, fences and painted crossings from OSM/BGT (spec kind "
                        "o3e-street-furniture@1); INVENTED shapes, positions from data")
    b.add_argument("--facade-observations", default=None, metavar="OBS_JSON",
                   help="opt-in (DEMO-12), needs --facades: per-building observed facts (kind "
                        "o3e-facade-observations@1: wall colour/material, floors, bays, shop, frame, year) replace "
                        "drawn values; each fact carries its source and licence class")
    b.add_argument("--facade-observations-open-only", action="store_true",
                   help="with --facade-observations: drop PRIVATE facts (city-texture derived, decision AB)")
    b.add_argument("--facade-scale", action="store_true",
                   help="opt-in (GEN-1, DESIGN_GEN1.md), needs --facades: building scale class (domestic, civic, "
                        "commercial) from footprint, use and era; storey profiles and a bay module by class")
    b.add_argument("--facade-order", action="store_true",
                   help="opt-in (GEN-4, DESIGN_GEN4.md), needs --facade-scale: civic order vocabulary on "
                        "non-domestic fronts (portal arch, free-standing columns and entablature, balconettes, "
                        "aedicule surrounds, consoles, mirrored composition) from class priors or an observed "
                        "order fact")
    b.add_argument("--facade-stable-seed", action="store_true",
                   help="opt-in (WEB-3, research/places/web3/DESIGN_NOTES.md A), needs --facades: seed every facade draw by "
                        "the building's stable source key and a frame-free wall plane instead of the sequential feature "
                        "id, so a building gets the same facade in any chunk grid")
    b.add_argument("--building-shapes", default=None, metavar="SHAPES_JSON",
                   help="opt-in (DEMO-14): lidar-corrected building shells, kind o3e-building-shapes@1 (DESIGN.md 17)")
    b.add_argument("--building-shapes-sha256", default=None, help="with --building-shapes: required file sha256")
    b.add_argument("--require-bound-shapes", action="store_true",
                   help="ACC-8: refuse every legacy shapes version (@1-@3), even one produced on this release (needs lidar-shapes@5). "
                        "The per-building observation binding itself is always on and cannot be disabled")
    b.add_argument("--height-facts", default=None, metavar="HEIGHT_JSON",
                   help="opt-in (HGT-1, DESIGN_HGT1.md), needs --facades: per-building wall-top height facts "
                        "(height_facts.py run; o3e-facade-observations@1, fact `height`) re-extrude released boxes, "
                        "visual and collision")
    b.add_argument("--height-facts-sha256", default=None, help="with --height-facts: required file sha256")
    b.add_argument("--roof-colour-facts", default=None, metavar="FACTS_JSON",
                   help="opt-in (CV-9, research/places/cv9/DESIGN.md), needs --facades: pinned per-building roof colour facts "
                        "(tools/roof_colour_measure.py: o3e-roof-colour-facts@1, bound to the release by exact keys and footprint digest) give the roof of each "
                        "building that has one a flat colour material. Owner override of the failed CV-8 bar RX. Needs "
                        "--roof-colour-facts-sha256 and --roof-colour-denylist")
    b.add_argument("--roof-colour-facts-sha256", default=None, help="with --roof-colour-facts: required file sha256")
    b.add_argument("--roof-colour-denylist", default=None, metavar="DENYLIST_JSON",
                   help="with --roof-colour-facts: the owner's private denylist (data root, never in the repo; an empty list is "
                        "explicit; a symlink or an empty file is refused)")
    b.add_argument("--roof-colour-denylist-sha256", default=None, help="with --roof-colour-facts: required denylist sha256")
    b.add_argument("--daylight", action="store_true",
                   help="opt-in (DEMO-22): daylight sky (place, date, ~45 deg afternoon sun, haze, stock sky "
                        "gradients) and matte ground materials with macro wear and AO (DESIGN.md 18)")
    b.add_argument("--road-look", nargs="?", const="auto", default=None, metavar="STYLE",
                   help="opt-in (ROAD-1): kerb bands, kerb faces where the release has a step, gutter bands, paving "
                        "along the kerb, released lane arrows (visual only; DESIGN.md 21). STYLE: auto (by the "
                        "release's country) or one of road.STYLES")
    b.add_argument("--drop-trees", choices=("all", "unconfirmed"), default=None,
                   help="opt-in (FELLS-1): leave released trees out, visual and trunk collision: all, or those not "
                        "confirmed by --tree-evidence (DESIGN_FELLS1.md)")
    b.add_argument("--tree-evidence", default=None, metavar="EVIDENCE_JSON",
                   help="with --drop-trees unconfirmed: kind o3e-tree-evidence@1 (tools/beamng/place_evidence.py)")
    b.add_argument("--tree-policy", choices=("admit-credible",), default=None,
                   help="opt-in (TREE-1, DESIGN_TREE1.md): keep only released trees whose existence is credible "
                        "(street zone + OSM-confirmed via --tree-evidence; no lidar-only rule met its development bar), drawn "
                        "as PROCEDURAL leaf-on crowns; excludes --drop-trees")
    b.add_argument("--waterfront", default=None, metavar="SPEC_JSON",
                   help="opt-in (FELLS-5): waterfront and ground details from a data file (kind o3e-waterfront@1): "
                        "paving overrides (needs --road-look), old rails in the carriageway, lamp posts, bollards, "
                        "benches, railings, quay coping, water look; DESIGN_FELLS5.md")
    b.add_argument("--roof-elements", nargs="?", const="prior", default=None, metavar="ROOF_OBS_JSON",
                   help="opt-in (ROOF-1, DESIGN_ROOF1.md): parapets, chimneys, dormers, plant boxes, pediments on "
                        "the drawn roofs (visual only); observed from an o3e-roof-observations@1 file "
                        "(roof_elements.py measure), INFERRED priors where the lidar cannot see the roof or "
                        "without a file")
    b.add_argument("--pavilion-order", default=None, metavar="PAV_OBS_JSON",
                   help="opt-in (PAV-1, DESIGN_PAV1.md), needs --facade-order and --roof-elements OBS: small free-standing "
                        "buildings with a lidar hip/pyramid roof (pavilion.py measure) drawn as pavilions: hipped "
                        "standing-seam roof, cupola where the lidar sees one, eaves on brackets, trim, base, transoms "
                        "(visual only)")
    b.add_argument("--pavilion-facts", default=None, metavar="FACTS_JSON",
                   help="with --pavilion-order: OBSERVED pavilion element facts (kind o3e-pavilion-facts@1)")
    b.add_argument("--plaza-paving", default=None, metavar="SPEC_JSON",
                   help="opt-in (PAV-1), needs --road-look: paving evidence (kind o3e-paving-spec@1): OBSERVED facts "
                        "for walks and pedestrian areas, area surface tags, INFERRED material of paving_stones walks "
                        "learned from nearby observations")
    b.add_argument("--material-library", default=None, metavar="ROOT",
                   help="opt-in (TEX-1, DESIGN_TEX1.md), needs --facades: shared CC0 material library (DEMO-3 "
                        "manifest format): per building a brick/paint/render structure set and a tint from the "
                        "observed wall colour, else an era prior with a per-building step; stone trim and pre-war "
                        "slate roofs")
    b.add_argument("--brick-tint-bounds", action="store_true",
                   help="opt-in (COLOR-2, research/places/color1/DESIGN.md 4.3), needs --material-library: CIELAB "
                        "envelope on the prior brick wall tints, fewer salmon/orange facades, 5 value steps; "
                        "observed walls are never clamped (visual only)")
    b.add_argument("--us-markings", default=None, metavar="OSM_JSON",
                   help="opt-in (MARK-2, DESIGN_MARK2.md): US road markings (centre and lane lines, crosswalks, stop lines, parking stalls) INFERRED from the tags of the OSM overpass file the release was built from (sha256 checked); visual only")
    b.add_argument("--us-markings-surface-gate", action="store_true",
                   help="opt-in (MARK-3, research/places/mark3/DESIGN.md; needs --us-markings): no US marking on a carriageway whose drawn surface is sett, cobblestone, brick or paving stones, unless OSM tags the crossing as marked; unknown surface keeps today's markings")
    b.add_argument("--osm-furniture", default=None, metavar="SPEC_JSON",
                   help="opt-in (FURN-1, DESIGN_FURN1.md): OSM point furniture in the route corridor (street lamps, "
                        "benches, bins, bike stands, bollards, post boxes, hydrants, planters, picnic tables; spec kind "
                        "o3e-osm-furniture@1); INVENTED shapes, positions from OSM; objects another owner claims "
                        "(release, --furniture, --waterfront) are left to it")
    b.add_argument("--level", default=None,
                   help="the ONE level id: zip name, levels/<id>/ folder and every path inside (default "
                        "o3e_rotterdam_demo2; required when the route file names a place)")
    b.add_argument("--no-zip", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--package", default=None)
    c.add_argument("--zip", default=None, help="FELLS-8: check a mod zip's level identity only")
    c.add_argument("--level", default=None, help="with --zip: the expected level id (default: the zip's name)")
    c.add_argument("--route", default=None)
    c.add_argument("--obstruction", action="store_true", help="also gate on the DEMO-9 lane clearance check")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        if a.level is None:                        # FELLS-8: never a Rotterdam id for another place by default
            from beamng import route as RT
            if RT.load_spec(a.route).get("place"):
                ap.error("--level is required when the route file names a place")
            a.level = "o3e_rotterdam_demo2"
        _t0, _c0 = time.monotonic(), time.process_time()
        rep = B.build(a.release, a.out, a.route, a.materials, a.replacements, a.level, write_zip=not a.no_zip,
                      ortho_root=a.ortho, ortho_ground=not a.ortho_roofs_only, trees=a.trees,
                      street=a.street, facades=a.facades, furniture=a.furniture,
                      facade_observations=a.facade_observations,
                      facade_obs_open_only=a.facade_observations_open_only,
                      facade_scale=a.facade_scale,
                      building_shapes=a.building_shapes, building_shapes_sha256=a.building_shapes_sha256,
                      daylight=a.daylight, road_look=a.road_look, drop_trees=a.drop_trees,
                      tree_evidence=a.tree_evidence, waterfront=a.waterfront,
                      roof_elements=a.roof_elements,
                      **({"tree_policy": a.tree_policy} if a.tree_policy else {}),
                      **({"material_library": a.material_library} if a.material_library else {}),
                      **({"facade_order": True} if a.facade_order else {}),
                      **({"brick_tint_bounds": True} if a.brick_tint_bounds else {}),
                      **({"facade_stable_seed": True} if a.facade_stable_seed else {}),
                      **({"require_bound_shapes": True} if a.require_bound_shapes else {}),
                      **({"pavilion_order": a.pavilion_order, "pavilion_facts": a.pavilion_facts}
                         if a.pavilion_order or a.pavilion_facts else {}),
                      **({"plaza_paving": a.plaza_paving} if a.plaza_paving else {}),
                      **({"height_facts": a.height_facts, "height_facts_sha256": a.height_facts_sha256}
                         if a.height_facts else {}),
                      **({"roof_colour_facts": a.roof_colour_facts, "roof_colour_facts_sha256": a.roof_colour_facts_sha256,
                          "roof_colour_denylist": a.roof_colour_denylist,
                          "roof_colour_denylist_sha256": a.roof_colour_denylist_sha256}
                         if a.roof_colour_facts or a.roof_colour_facts_sha256 or a.roof_colour_denylist
                         or a.roof_colour_denylist_sha256 else {}),
                      **({"us_markings": a.us_markings} if a.us_markings else {}),
                      **({"us_markings_surface_gate": True} if a.us_markings_surface_gate else {}),
                      **({"osm_furniture": a.osm_furniture} if a.osm_furniture else {}))
        _write_timing(a.out, a.level, time.monotonic() - _t0, time.process_time() - _c0, not a.no_zip)
        return exit_code(rep)
    if a.zip:
        bad = CK.level_identity(a.zip, a.level)
        print(json.dumps({"zip": a.zip, "level_identity_ok": not bad, "problems": bad}, indent=1))
        return 0 if not bad else 1
    if not a.package:
        ap.error("check needs --package or --zip")
    rep = CK.check_package(a.package, a.route, obstruction=a.obstruction)
    print(json.dumps({k: v for k, v in rep.items() if k != "route"}, indent=1, default=str))
    if "route" in rep:
        r = rep["route"]
        print(json.dumps({k: r[k] for k in ("length_m", "lines", "gap_runs", "pass")}, indent=1)[:4000])
    return 0 if rep["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
