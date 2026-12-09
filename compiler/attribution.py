"""ATTR-1: attribution / licensing manifest of one compiled region release (compiler/DESIGN_ATTR1.md).

A read-only transform of a verified release plus the acquisition sidecars it was built from; written OUTSIDE the
release and bound to it by the manifest digest. Fail closed: any contributing source without complete licence data
raises AttributionError and leaves no output. Open licence questions are listed as unresolved, never decided.
Distribution status is the constant BLOCKED. Not legal advice.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from . import canon
from .release_integrity import ReleaseIntegrityError, check_release
from .store import atomic_write_bytes, mkdirs
from .observations import ProvenanceError
from .terms import TermsRegistry

RULES_PATH = Path(__file__).resolve().parent / "terms" / "attribution.json"
MANIFEST_NAME = "attribution_manifest.json"
TEXT_NAME = "ATTRIBUTION.txt"
DISTRIBUTION_STATUS = "BLOCKED"          # owner directive 2026-12-06; deliberately not configurable
DISTRIBUTION_REASON = ("Compiled geographic distribution is blocked until the applicable obligations are established "
                       "(owner directive 2026-12-06). A complete attribution list does not lift the block.")

FREE = {"CC0-1.0", "PDM-1.0"}            # no attribution duty
LICENCE_URLS = {"CC0-1.0": "https://creativecommons.org/publicdomain/zero/1.0/",
                "PDM-1.0": "https://creativecommons.org/publicdomain/mark/1.0/",
                "CC-BY-4.0": "https://creativecommons.org/licenses/by/4.0/",
                "NLOD-2.0": "https://data.norge.no/nlod/en/2.0",
                "ODbL-1.0": "https://opendatacommons.org/licenses/odbl/1-0/"}
DERIVED_SOURCE = "o3e.derived"           # compiler-made remainder features (real/scene.py); terms name the real sources
_AHN5 = re.compile(r"ahn[\s._-]?[56](?!\d)", re.IGNORECASE)


class AttributionError(ValueError):
    pass


def _fail(code, detail):
    raise AttributionError(f"{code}: {detail}")


def _atoms(licence_id: str, what: str) -> list:
    out = licence_id.split(" AND ")
    for a in out:
        if a not in LICENCE_URLS:
            _fail("LICENCE_UNKNOWN", f"{what}: licence {a!r}")
    return out


def _json(path: Path, code: str):
    try:
        raw = path.read_bytes()
        return raw, json.loads(raw)
    except (OSError, ValueError) as e:
        _fail(code, f"{path.name}: {type(e).__name__}")


def _sidecar(payload: Path, what: str, reviewed=()):
    side = payload.with_name(payload.name + ".provenance.json")
    if not side.is_file():
        _fail("SIDECAR_MISSING", f"{what}: {side.name}")
    raw, sc = _json(side, "SIDECAR_UNREADABLE")
    if not sc.get("licence_id") and isinstance(sc.get("licence"), str):
        # a reviewed mapping of ONE sidecar's free-text licence, pinned to payload and text; never parsed or guessed
        text = hashlib.sha256(sc["licence"].encode()).hexdigest()
        for m in reviewed:
            if m["payload_sha256"] == sc.get("sha256") and m["licence_text_sha256"] == text:
                sc = dict(sc, licence_id=m["licence_id"], licence_id_source="REVIEWED_MAPPING")
    for k in ("licence_id", "attribution", "sha256"):
        if not isinstance(sc.get(k), str) or not sc[k].strip():
            _fail("SIDECAR_INCOMPLETE", f"{what}: sidecar lacks {k}")
    return raw, sc


def _urls(sc: dict) -> list:
    u = sc.get("source_urls_or_queries") or sc.get("url") or []
    u = [u] if isinstance(u, str) else u
    return [x for x in u if isinstance(x, str) and "http" in x]


def _version(sc: dict) -> str:
    return sc.get("source_version") or sc.get("producer") or sc.get("http_last_modified") or "unrecorded"


def _label_licence(label: str, registry: TermsRegistry, what: str) -> str:
    """A sidecar licence label -> SPDX expression, only through the registry or known SPDX ids (never free text)."""
    for r in registry.records.values():
        if label in r.get("sidecar_licence_ids", []):
            return r["licence_id"]
    _atoms(label, what)
    return label


def _upstream_leaves(obj, what: str):
    if isinstance(obj, dict):
        if "path" in obj or "laz" in obj:
            if not isinstance(obj.get("sha256"), str):
                _fail("UPSTREAM_UNBOUND", f"{what}: upstream input without sha256")
            yield obj
            return
        for k in sorted(obj):
            yield from _upstream_leaves(obj[k], what)
    elif isinstance(obj, list):
        for v in obj:
            yield from _upstream_leaves(v, what)
    else:
        _fail("UPSTREAM_UNRECOGNISED", f"{what}: cannot interpret upstream input record {str(obj)[:40]!r}")


def _upstream(sc: dict, data_root: Path, carried: set, registry, what: str, seen: set, reviewed) -> list:
    """Inputs a derived observation document was made from (recursive). Their duties must be carried by `carried`."""
    if "inputs" not in sc:
        return []
    out = {}
    for leaf in _upstream_leaves(sc["inputs"], what):
        p = Path(leaf.get("path") or leaf.get("laz"))
        p = (p if p.is_absolute() else data_root / p).resolve()
        if not p.is_relative_to(data_root.resolve()):
            _fail("UPSTREAM_OUTSIDE_DATA_ROOT", f"{what}: {p.name}")
        want = leaf["sha256"].removeprefix("sha256:")
        name = f"{what} <- {p.name}"
        _, usc = _sidecar(p, name, reviewed)
        if usc["sha256"] != want:
            _fail("UPSTREAM_CHANGED", f"{name}: sidecar sha256 differs from the one the derived document used")
        if want in seen:
            continue
        seen.add(want)
        lic = _label_licence(usc["licence_id"], registry, name)
        lost = set(_atoms(lic, name)) - FREE - carried
        if lost:
            _fail("UPSTREAM_LICENCE_NOT_CARRIED", f"{name}: {sorted(lost)} is not in the derived record's licence")
        deeper = _upstream(usc, data_root, carried, registry, name, seen, reviewed)
        if not _urls(usc) and not deeper:
            _fail("SOURCE_URL_MISSING", name)
        out[(p.name, want)] = {"file": p.name, "digest": "sha256:" + want, "source_id": leaf.get("source_id", ""),
                               "licence_id": lic, "licence_id_source": usc.get("licence_id_source", "SIDECAR"),
                               "attribution": usc["attribution"], "urls": _urls(usc),
                               "version": _version(usc),
                               "retrieved": usc.get("retrieval_time_utc") or usc.get("downloaded_utc") or "unrecorded",
                               "upstream": deeper}
    return [out[k] for k in sorted(out)]


def _flatten(entries):
    for e in entries:
        yield e
        yield from _flatten(e["upstream"])


def _load_rules(path: Path):
    raw, doc = _json(Path(path), "RULES_UNREADABLE")
    if doc.get("schema") != "o3e.attribution_rules" or doc.get("schema_version") != 1:
        _fail("RULES_UNREADABLE", "unsupported attribution rules schema")
    return canon.digest_bytes(raw), doc["records"], doc.get("reviewed_labels") or []


def build(release_dir, region_path, data_root, rules_path: Path = RULES_PATH) -> dict:
    """-> the attribution manifest document (without the text digest). Raises AttributionError."""
    release_dir, data_root = Path(release_dir), Path(data_root)
    try:
        chk = check_release(release_dir)
    except ReleaseIntegrityError as e:
        _fail("RELEASE_NOT_INTACT", str(e))
    man = chk["manifest"]
    _, region = _json(Path(region_path), "REGION_UNREADABLE")
    if region.get("name") != man.get("region"):
        _fail("REGION_MISMATCH", f"release is {man.get('region')!r}, config is {region.get('name')!r}")
    registry = TermsRegistry.load()
    cfg = man.get("config") or {}
    if cfg.get("terms_registry") != registry.digest:
        _fail("TERMS_REGISTRY_MISMATCH", "the release was built with a different terms registry; recompile first")
    rules_digest, rules, reviewed = _load_rules(rules_path)

    # 1. declared scene inputs and derived-product inputs, with sidecars the manifest bound
    declared = [("scene", r, (region.get("inputs") or {}).get(r["name"])) for r in man.get("inputs") or []]
    for product, d in sorted((cfg.get("derived_products") or {}).items()):
        specs = dict(region.get("inputs") or {})
        specs.update(((region.get("derived_products") or {}).get(product) or {}).get("inputs") or {})
        declared += [(f"derived:{product}", r, specs.get(r["name"])) for r in d.get("inputs") or []]
    if not declared:
        _fail("NO_INPUTS", "release declares no inputs")
    sources, terms_of = {}, {}
    for use, rec, spec in declared:
        name, sid = rec["name"], rec["source_id"]
        if spec is None or spec.get("source_id") != sid:
            _fail("REGION_MISMATCH", f"input {name} ({sid}) is not declared like this in the region config")
        key = (sid, name, rec["digest"])
        if key in sources:
            sources[key]["used_by"] = sorted(set(sources[key]["used_by"]) | {use})
            continue
        raw, sc = _sidecar(data_root / spec["path"], name)
        if canon.digest_bytes(raw) != rec["sidecar"] or "sha256:" + sc["sha256"] != rec["digest"]:
            _fail("SIDECAR_CHANGED", f"{name}: sidecar is not the one bound by the release")
        covering = registry.covering(sid)
        if len(covering) != 1:
            _fail("UNKNOWN_TERMS", f"{name}: source {sid!r} is covered by {len(covering)} terms records")
        term = covering[0]
        trec = registry.records[term]
        try:
            registry.check_product(sid, rec["digest"], name)
        except ProvenanceError as e:
            _fail("UNKNOWN_TERMS", str(e))
        if sc["licence_id"] != trec["licence_id"] and sc["licence_id"] not in trec.get("sidecar_licence_ids", []):
            _fail("LICENCE_MISMATCH", f"{name}: sidecar label {sc['licence_id']!r} != {trec['licence_id']}")
        up = _upstream(sc, data_root, set(_atoms(trec["licence_id"], name)), registry, name, set(), reviewed)
        if not _urls(sc) and not up:
            _fail("SOURCE_URL_MISSING", name)
        terms_of[key] = term
        sources[key] = {"name": name, "source_id": sid, "used_by": [use], "digest": rec["digest"],
                        "version": _version(sc), "urls": _urls(sc),
                        "retrieved": sc.get("retrieval_time_utc") or sc.get("downloaded_utc") or "unrecorded",
                        "terms": term, "attribution": sc["attribution"], "upstream": up}

    # 2. what the delivered features and relations actually reference
    _, prov = _json(release_dir / "provenance.json", "PROVENANCE_UNREADABLE")
    declared_ids = {k[0] for k in sources}
    used_terms = set((man.get("terms") or {}).get("terms_used") or []) | set(terms_of.values())
    records = [o["provenance"] for f in prov.get("features") or [] for o in f["observations"]]
    records += [r["provenance"] for r in prov.get("relations") or []]
    for p in records:
        if p["source_id"] != DERIVED_SOURCE and p["source_id"] not in declared_ids:
            _fail("UNDECLARED_SOURCE", f"provenance source {p['source_id']!r} is not a declared input")
        if not p.get("terms"):
            _fail("UNKNOWN_TERMS", f"provenance of {p['source_id']} references no terms record")
        used_terms |= set(p["terms"])

    # 3. per terms record: licence + attribution rule
    mandatory, courtesy, unresolved, terms_out = set(), set(), {}, {}
    for t in sorted(used_terms):
        if t not in registry.records:
            _fail("UNKNOWN_TERMS", f"unresolvable terms record {t!r}")
        trec = registry.records[t]
        rule = rules.get(t)
        if rule is None:
            _fail("NO_ATTRIBUTION_RULE", t)
        atoms = _atoms(trec["licence_id"], t)
        must = list(rule.get("mandatory") or [])
        if trec.get("attribution") and trec["attribution"] not in must:
            must.append(trec["attribution"])                 # the registry's own wording is preserved too
        if (trec.get("attribution_required") or set(atoms) - FREE) and not must:
            _fail("NO_MANDATORY_ATTRIBUTION", t)
        users = [s for k, s in sources.items() if terms_of[k] == t]
        users += [s for s in sources.values() if t in registry.covering(s["source_id"]) and s not in users]
        if not users and not trec.get("synthetic"):
            _fail("NO_SOURCE_FOR_TERMS", f"{t} is referenced but no declared input (with URL) is covered by it")
        mandatory |= set(must)
        courtesy |= set(rule.get("courtesy") or [])
        cands = rule.get("licence_candidates") or {}
        terms_out[t] = {"publisher": rule["publisher"], "links": rule.get("links") or [], "mandatory": must,
                        "licences": [{"id": a, "url": LICENCE_URLS[a],
                                      "status": "UNRESOLVED" if a in cands else "RECORDED",
                                      "candidates": cands.get(a, [a])} for a in atoms]}
        for u in rule.get("unresolved") or []:
            unresolved[u["id"]] = {"id": u["id"], "text": u["text"], "terms": t}

    # 4. per source: sidecar attributions (preserved), AHN5 guard, upstream duties
    out_sources = []
    for key in sorted(sources):
        s = sources[key]
        term = terms_of[key]
        rule = rules[term]
        info = terms_out[term]
        required = bool(registry.records[term].get("attribution_required"))
        (mandatory if required else courtesy).add(s["attribution"])
        for e in [s] + list(_flatten(s["upstream"])):
            seen_text = " ".join([e.get("source_id", ""), e["version"], e["attribution"]] + e["urls"])
            if _AHN5.search(seen_text) and not rule.get("ahn5"):
                _fail("AHN5_ATTRIBUTION", f"{s['name']}: AHN5/6 data under {term}, which does not require its credit")
            if e is not s:
                free = not set(_atoms(e["licence_id"], s["name"])) - FREE
                (courtesy if free else mandatory).add(e["attribution"])
            if e["version"] == "unrecorded":
                unresolved["VERSION_UNRECORDED"] = {"id": "VERSION_UNRECORDED", "terms": term,
                                                    "text": "At least one source has no recorded version."}
        out_sources.append(dict(s, licences=info["licences"]))

    # 5. transformation grids recorded by the coordinate conversion
    grids = []
    for g in (cfg.get("coordinate_conversion") or {}).get("grids") or []:
        missing = [k for k in ("name", "sha256", "licence_id", "producer", "url", "version") if not g.get(k)]
        if missing:
            _fail("GRID_INCOMPLETE", f"{g.get('name')}: lacks {missing}")
        atoms = _atoms(g["licence_id"], g["name"])
        text = f"{g['name']}: {g['producer']} ({g['licence_id']})"
        (mandatory if set(atoms) - FREE else courtesy).add(text)
        if "Kartverket" in g["producer"]:
            mandatory.add("©Kartverket")                      # owner directive: whenever Kartverket data contributes
        grids.append({k: g[k] for k in ("name", "sha256", "licence_id", "producer", "url", "version")})

    # 6. imagery measurements that live in marking values rather than in a declared input
    if "markings.json" in man["products"]:
        _, mk = _json(release_dir / "markings.json", "MARKINGS_UNREADABLE")
        if "MEASURED-ONE-ROAD" in json.dumps([mk.get("markings"), mk.get("lane_tables")]):
            unresolved["PDOK_ORTHO_MEASUREMENT"] = {
                "id": "PDOK_ORTHO_MEASUREMENT", "terms": "",
                "text": "Marking values were measured on PDOK aerial imagery (compiler/real/markings/SOURCES.md), "
                        "which has no terms record; its CC BY 4.0 status is not confirmed from a primary source and "
                        "whether a measured value carries an attribution duty is open."}

    return {"schema": "o3e.attribution_manifest", "schema_version": 1, "region": man["region"],
            "release_manifest": chk["manifest_digest"], "terms_registry": registry.digest,
            "attribution_rules": rules_digest, "distribution_status": DISTRIBUTION_STATUS,
            "distribution_reason": DISTRIBUTION_REASON, "terms_used": sorted(used_terms), "terms": terms_out,
            "sources": out_sources, "transformation_grids": grids, "mandatory_attribution": sorted(mandatory),
            "courtesy_attribution": sorted(courtesy - mandatory),
            "modification_notice": "The source data has been modified: it was transformed, clipped, combined and "
                                   "meshed by the open3dearth compiler.",
            "unresolved": [unresolved[k] for k in sorted(unresolved)]}


def render_text(doc: dict) -> bytes:
    lines = [f"Attribution for region {doc['region']}", f"Release manifest: {doc['release_manifest']}",
             f"Distribution status: {doc['distribution_status']}. {doc['distribution_reason']}", "",
             "Mandatory attribution:"]
    lines += [f"  {s}" for s in doc["mandatory_attribution"]]
    lines += ["", "Courtesy attribution:"] + [f"  {s}" for s in doc["courtesy_attribution"]]
    lines += ["", doc["modification_notice"], "", "Licences:"]
    lics = {(x["id"], x["url"], x["status"]) for t in doc["terms"].values() for x in t["licences"]}
    lines += [f"  {i} {u}" + (" (UNRESOLVED)" if s == "UNRESOLVED" else "") for i, u, s in sorted(lics)]
    lines += ["", "Unresolved:"] + [f"  {u['id']}: {u['text']}" for u in doc["unresolved"]]
    lines += ["", f"Sources, versions and URLs: {MANIFEST_NAME}"]
    return ("\n".join(lines) + "\n").encode()


def write(release_dir, region_path, data_root, out_dir, rules_path: Path = RULES_PATH) -> dict:
    """Write ATTRIBUTION.txt then the JSON manifest (commit point, binds the text). A failed run leaves neither."""
    release_dir, out = Path(release_dir), Path(out_dir)
    if out.resolve().is_relative_to(release_dir.resolve()):
        _fail("OUTPUT_INSIDE_RELEASE", "the release directory is immutable; choose another output directory")
    mkdirs(out)
    for n in (MANIFEST_NAME, TEXT_NAME):
        (out / n).unlink(missing_ok=True)
    doc = build(release_dir, region_path, data_root, rules_path)
    text = render_text(doc)
    doc["text_digest"] = canon.digest_bytes(text)
    atomic_write_bytes(out / TEXT_NAME, text)
    atomic_write_bytes(out / MANIFEST_NAME, canon.canonical_bytes(doc))
    return doc
