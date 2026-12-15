"""ATTR-1: attribution / licensing manifest of one compiled region release (compiler/DESIGN_ATTR1.md).

A read-only transform of a verified release plus the acquisition sidecars it was built from; written OUTSIDE the
release and bound to it by the manifest digest. Fail closed: any contributing source without complete licence data
raises AttributionError and leaves no output. Open licence questions are listed as unresolved, never decided.
Distribution status is the constant BLOCKED. Not legal advice.

ATTR-2 (compiler/DESIGN_ATTR2.md): licence names, URLs and required notices come from the terms record that governs
each use (a small SPDX table is the fallback for standard ids only; unknown ids fail closed). A release pins the
registry digest it was built with; every registry read of a run is answered by the current registry AND checked against
that pinned registry (a content-addressed snapshot in compiler/terms/snapshots), so records the release does not read
may change freely while any change to a record it reads fails (TERMS_RECORD_CHANGED).

ATTR-4 (compiler/DESIGN_ATTR4.md): a level's facade facts (build report facades.buildings[].observed) are credited
through the ONE terms record their fact source key maps to (rules fact_sources, pinned to reviewed source records);
an unknown key fails closed. Facts that are not distributable (PRIVATE class, or a record that does not grant
redistribution) are listed as distribution blockers; a distributable NOTICE refuses them. Upstream sidecar bytes are
pinned in the manifest. Reviewed credit_aliases collapse near-duplicate wordings in the rendered credit lists.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from . import canon
from .release_integrity import ReleaseIntegrityError, check_release
from .store import atomic_write_bytes, mkdirs
from .observations import ProvenanceError
from .terms import REGISTRY_PATH, TermsRegistry

RULES_PATH = Path(__file__).resolve().parent / "terms" / "attribution.json"
SNAPSHOT_DIR = Path(__file__).resolve().parent / "terms" / "snapshots"   # <sha256 hex>.json = exact registry bytes
MANIFEST_NAME = "attribution_manifest.json"
TEXT_NAME = "ATTRIBUTION.txt"
DISTRIBUTION_STATUS = "BLOCKED"          # owner directive 2026-12-06; deliberately not configurable
DISTRIBUTION_REASON = ("Compiled geographic distribution is blocked until the applicable obligations are established "
                       "(owner directive 2026-12-06). A complete attribution list does not lift the block.")

# Standard SPDX ids: id -> (name, canonical URL, no attribution duty). FALLBACK only: the governing terms record's own
# licence_name / licence_url win for the licence it states. A LicenseRef-* id is known only through its record (or a
# rules licence_refs entry for transformation grids, which have no record); any other id fails closed.
SPDX = {"CC0-1.0": ("Creative Commons CC0 1.0 Universal", "https://creativecommons.org/publicdomain/zero/1.0/", True),
        "PDM-1.0": ("Creative Commons Public Domain Mark 1.0", "https://creativecommons.org/publicdomain/mark/1.0/",
                    True),
        "CC-BY-3.0": ("Creative Commons Attribution 3.0 Unported", "https://creativecommons.org/licenses/by/3.0/",
                      False),
        "CC-BY-4.0": ("Creative Commons Attribution 4.0 International",
                      "https://creativecommons.org/licenses/by/4.0/", False),
        "CC-BY-SA-4.0": ("Creative Commons Attribution-ShareAlike 4.0 International",
                         "https://creativecommons.org/licenses/by-sa/4.0/", False),
        "NLOD-2.0": ("Norwegian Licence for Open Government Data 2.0", "https://data.norge.no/nlod/en/2.0", False),
        "ODbL-1.0": ("Open Data Commons Open Database License 1.0", "https://opendatacommons.org/licenses/odbl/1-0/",
                     False),
        "CDLA-Permissive-2.0": ("Community Data License Agreement - Permissive - Version 2.0",
                                "https://cdla.dev/permissive-2-0/", False),
        "Apache-2.0": ("Apache License, Version 2.0", "https://www.apache.org/licenses/LICENSE-2.0", False),
        "DL-DE-ZERO-2.0": ("Datenlizenz Deutschland - Zero - Version 2.0", "https://www.govdata.de/dl-de/zero-2-0",
                           True)}
USABLE = ("IN_USE", "REGISTERED")         # terms.STATUSES that may govern a released use
GRANTS = ("YES", "YES_WITH_CONDITIONS")
ASSET_PLACEHOLDER = "<asset name>"
DERIVED_SOURCE = "o3e.derived"           # compiler-made remainder features (real/scene.py); terms name the real sources
_AHN5 = re.compile(r"ahn[\s._-]?[56](?!\d)", re.IGNORECASE)


class AttributionError(ValueError):
    pass


def _fail(code, detail):
    raise AttributionError(f"{code}: {detail}")


def _text(v) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _is_url(v) -> bool:
    return _text(v) and v.startswith(("https://", "http://"))


def _licences(expr: str, rec, what: str, refs=None) -> list:
    """SPDX expression -> [{id, name, url, free}]. An atom the governing record `rec` states is described by that record
    (licence_name for a single licence; licence_url, ' | '-separated per atom for a combination); only an SPDX-table
    id or a LicenseRef-* id may be stated that way. Otherwise: the SPDX table, then `refs` (rules licence_refs).
    `free` = no attribution duty: the SPDX table for standard ids, the record's attribution_required for its own
    LicenseRef. Anything without a name and an http(s) URL fails closed (LICENCE_UNKNOWN)."""
    out = []
    ratoms = rec["licence_id"].split(" AND ") if rec else []
    rurls = rec["licence_url"].split(" | ") if rec and _text(rec.get("licence_url")) else []
    for a in expr.split(" AND "):
        name = url = None
        free = False
        if a in ratoms and (a in SPDX or a.startswith("LicenseRef-")):
            url = rurls[ratoms.index(a)] if len(rurls) == len(ratoms) else SPDX.get(a, (None, None))[1]
            name = (rec.get("licence_name") if len(ratoms) == 1 else None) or SPDX.get(a, (a,))[0]
            free = SPDX[a][2] if a in SPDX else rec.get("attribution_required") is False
        elif a in SPDX:
            name, url, free = SPDX[a]
        elif refs and a in refs:
            name, url, free = refs[a].get("name"), refs[a].get("url"), refs[a].get("free") is True
        if not (_text(name) and _is_url(url)):
            _fail("LICENCE_UNKNOWN", f"{what}: licence {a!r}")
        out.append({"id": a, "name": name, "url": url, "free": bool(free)})
    return out


def _rec_digest(r: dict) -> str:
    return canon.digest_bytes(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())


class _Pinned:
    """Every registry read of one run: answered by the current registry and required to give the same answer in the
    registry the release was built with (identical record content, identical coverage, identical label mapping).
    Records the run never reads may differ. When both are the same registry the check is trivially true."""

    def __init__(self, now: TermsRegistry, then: TermsRegistry):
        self.now, self.then = now, then

    def _same(self, a, b, what):
        if self.then is not self.now and a != b:
            _fail("TERMS_RECORD_CHANGED", f"{what} differs from the terms registry the release was built with "
                                          f"({self.then.digest}); recompile the release")

    def record(self, t: str) -> dict:
        r = self.now.records.get(t)
        if r is None:
            _fail("UNKNOWN_TERMS", f"unresolvable terms record {t!r}")
        old = self.then.records.get(t)
        self._same(_rec_digest(r), old is not None and _rec_digest(old), f"terms record {t}")
        return r

    def covering(self, source_id: str) -> list:
        c = self.now.covering(source_id)
        self._same(c, self.then.covering(source_id), f"the terms coverage of {source_id}")
        for t in c:
            self.record(t)
        return c

    def check_product(self, source_id: str, digest: str, what: str):
        self.covering(source_id)
        self.now.check_product(source_id, digest, what)

    def label(self, label: str):
        def find(reg):
            return [r["licence_id"] for r in reg.records.values() if label in r.get("sidecar_licence_ids", [])][:1]
        got = find(self.now)
        self._same(got, find(self.then), f"the sidecar licence label mapping of {label!r}")
        return got[0] if got else None


def _registries(pinned, registry_path, snapshot_dir):
    """-> (current registry, registry the release was built with). The latter comes from the content-addressed
    snapshot store; a missing snapshot fails closed as before (TERMS_REGISTRY_MISMATCH)."""
    now = TermsRegistry.load(registry_path)
    if pinned == now.digest:
        return now, now
    if not (isinstance(pinned, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", pinned)):
        _fail("TERMS_REGISTRY_MISMATCH", "the release records no usable terms registry digest; recompile first")
    p = Path(snapshot_dir) / (pinned.removeprefix("sha256:") + ".json")
    if not p.is_file():
        _fail("TERMS_REGISTRY_MISMATCH", "the release was built with a different terms registry and no snapshot of it "
                                         "exists in compiler/terms/snapshots; recompile first")
    raw = p.read_bytes()
    if canon.digest_bytes(raw) != pinned:
        _fail("TERMS_SNAPSHOT_CORRUPT", f"{p.name}: content does not match its name")
    try:
        doc = canon.migrate(json.loads(raw))
        recs = {}
        for r in doc["records"]:
            k = f"{r['terms_id']}@{r['version']}"
            if k in recs:
                raise ValueError(f"duplicate terms record {k}")
            recs[k] = r
    except (ValueError, KeyError, TypeError) as e:
        _fail("TERMS_SNAPSHOT_CORRUPT", f"{p.name}: {e}")
    return now, TermsRegistry(recs, pinned)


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


def _label_licence(label: str, registry: _Pinned, what: str) -> str:
    """A sidecar licence label -> SPDX expression, only through the registry's reviewed label mappings, else the label
    itself (checked by _licences: never free text)."""
    return registry.label(label) or label


def _upstream_leaves(obj, what: str):
    if isinstance(obj, dict):
        if isinstance(obj.get("path"), str) or isinstance(obj.get("laz"), str):   # an input NAMED "laz" is not a leaf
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


def _upstream(sc: dict, data_root: Path, carrier: dict, registry, what: str, seen: set, reviewed) -> list:
    """Inputs a derived observation document was made from (recursive). Their duties must be carried by the terms
    record `carrier` that governs the derived document."""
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
        sraw, usc = _sidecar(p, name, reviewed)
        if usc["sha256"] != want:
            _fail("UPSTREAM_CHANGED", f"{name}: sidecar sha256 differs from the one the derived document used")
        if want in seen:
            continue
        seen.add(want)
        lic = _label_licence(usc["licence_id"], registry, name)
        lics = _licences(lic, carrier, name)
        lost = {x["id"] for x in lics if not x["free"]} - set(carrier["licence_id"].split(" AND "))
        if lost:
            _fail("UPSTREAM_LICENCE_NOT_CARRIED", f"{name}: {sorted(lost)} is not in the derived record's licence")
        deeper = _upstream(usc, data_root, carrier, registry, name, seen, reviewed)
        if not _urls(usc) and not deeper:
            _fail("SOURCE_URL_MISSING", name)
        out[(p.name, want)] = {"file": p.name, "digest": "sha256:" + want, "sidecar": canon.digest_bytes(sraw),
                               "source_id": leaf.get("source_id", ""),
                               "licence_id": lic, "licence_id_source": usc.get("licence_id_source", "SIDECAR"),
                               "licences": lics,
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
    fsrc, aliases = doc.get("fact_sources") or {}, doc.get("credit_aliases") or {}
    for k, e in fsrc.items():
        if not (isinstance(e, dict) and _text(e.get("terms")) and isinstance(e.get("source_records"), list)
                and all(isinstance(d, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", d) for d in e["source_records"])):
            _fail("RULES_UNREADABLE", f"fact source {k!r} needs terms and a list of source record digests")
    if not all(_text(a) and _text(c) and c not in aliases for a, c in aliases.items()):
        _fail("RULES_UNREADABLE", "credit aliases must map text to a canonical text that is not itself an alias")
    return (canon.digest_bytes(raw), doc["records"], doc.get("reviewed_labels") or [], doc.get("licence_refs") or {},
            fsrc, aliases)


def _expand(strings, names) -> list:
    """Registry/rule wording with the asset placeholder -> one line per asset actually used (deduplicated, ordered)."""
    out = []
    for s in strings:
        for x in ([s.replace(ASSET_PLACEHOLDER, n) for n in names] if ASSET_PLACEHOLDER in s and names else [s]):
            if x not in out:
                out.append(x)
    return out


def _assets(texture_sets, rules, registry: _Pinned) -> list:
    """Adapter material sets (the BeamNG build report's texture_sets_used shape: name -> {asset_id, source, licence})
    -> asset uses resolved to exactly one terms record via the rules' asset_hosts and the record's source prefix."""
    hosts = {}
    for t, r in rules.items():
        for h in r.get("asset_hosts") or []:
            hosts.setdefault(h, []).append(t)
    out = []
    for name in sorted(texture_sets or {}):
        e = texture_sets[name] if isinstance(texture_sets[name], dict) else {}
        aid, url, lic = e.get("asset_id"), e.get("source"), e.get("licence")
        if not (_text(aid) and _is_url(url) and _text(lic)):
            _fail("ASSET_INCOMPLETE", f"material set {name!r} needs asset_id, an http(s) source page and a licence")
        ts = hosts.get(urlparse(url).hostname, [])
        if len(ts) != 1:
            _fail("ASSET_UNKNOWN", f"material set {name!r}: {urlparse(url).hostname!r} maps to {len(ts)} terms records")
        trec = registry.record(ts[0])
        if len(trec["source_prefixes"]) != 1 or trec.get("products") is not None:
            _fail("ASSET_UNKNOWN", f"material set {name!r}: {ts[0]} has no single source prefix")
        sid = trec["source_prefixes"][0] + aid
        if registry.covering(sid) != ts:
            _fail("UNKNOWN_TERMS", f"material set {name!r}: {sid} is not covered by {ts[0]} alone")
        if lic != trec["licence_id"] and lic not in trec.get("sidecar_licence_ids", []):
            _fail("LICENCE_MISMATCH", f"material set {name!r}: licence {lic!r} != {trec['licence_id']}")
        out.append({"set": name, "asset_id": aid, "source_id": sid, "url": url, "terms": ts[0]})
    return out


def texture_sets_from_report(path, rep=None) -> dict:
    """The material sets a BeamNG build report says it used (texture_sets_used, plus facade material_library sets).
    `rep`: the already parsed report (read once by write())."""
    if rep is None:
        _, rep = _json(Path(path), "ASSETS_UNREADABLE")
    sets = dict(rep.get("texture_sets_used") or {})
    for k, v in (((rep.get("facades") or {}).get("material_library") or {}).get("sets") or {}).items():
        v = {f: v.get(f) for f in ("asset_id", "source", "licence")}
        if k in sets and sets[k] != v:
            _fail("ASSETS_UNREADABLE", f"material set {k!r} is reported twice with different content")
        sets[k] = v
    return sets


FACT_CLASSES = ("OPEN", "PRIVATE")
RELEASE_ID_NAMESPACES = ("wall",)        # fact ids naming parts of the release itself (facade.RELEASE_ID_NAMESPACES)


def facts_from_report(path, loaded=None) -> dict:
    """ATTR-4: the facade facts a BeamNG build report says it applied, read as data (no adapter import):
    {report: sha256 of the report bytes, facts: [(building, fact, record)], sources: {key: source record},
    credits: [credit entries]}. The report digest is pinned in the manifest."""
    raw, rep = loaded or _json(Path(path), "REPORT_UNREADABLE")
    fac = rep.get("facades") or {}
    if not isinstance(fac, dict) or not isinstance(fac.get("buildings") or {}, dict):
        _fail("FACTS_MALFORMED", "facades.buildings must be an object")
    facts = []
    for fid, b in sorted((fac.get("buildings") or {}).items()):
        obs = b.get("observed") if isinstance(b, dict) else None
        if obs is None:
            continue
        if not isinstance(obs, dict):
            _fail("FACTS_MALFORMED", f"{fid}: observed must be an object")
        facts += [(fid, name, f) for name, f in sorted(obs.items())]
    o = fac.get("observations")
    if facts and not (isinstance(o, dict) and isinstance(o.get("sources"), dict)
                      and isinstance(o.get("credits"), list)):
        _fail("FACTS_MALFORMED", "observed facts without facades.observations sources and credits")
    o = o if isinstance(o, dict) else {}
    return {"report": canon.digest_bytes(raw), "release": rep.get("release"), "facts": facts,
            "sources": o.get("sources") or {},
            "credits": o.get("credits") or []}


def _fact_keys(fid, name, f) -> list:
    if not (isinstance(f, dict) and f.get("licence_class") in FACT_CLASSES and _text(f.get("source"))
            and isinstance(f.get("ids") or [], list) and all(isinstance(i, str) for i in f.get("ids") or [])):
        _fail("FACTS_MALFORMED", f"fact {name!r} of {fid} needs a source text, a licence class and text ids")
    keys = sorted({ns for ns, sep, _ in (i.partition(":") for i in f.get("ids") or [])
                   if sep and ns not in RELEASE_ID_NAMESPACES})
    if not keys:
        _fail("FACT_SOURCE_MISSING", f"fact {name!r} of {fid} cites no fact source (ids <key>:...); it cannot be "
                                     "credited")
    return keys


def _facts(fx, fact_rules, now: TermsRegistry, accepted=()):
    """Facade facts -> (fact_sources, fact_credits, blockers). Every cited source key must have a rules entry whose
    reviewed source record digests include the report's record for that key, and its terms record must exist; else
    fail closed. A key is not distributable when any fact citing it is PRIVATE, its record does not grant
    redistribute_compiled, or its record's fact_class is not OPEN."""
    per_key, by_text = {}, {}
    for fid, name, f in fx["facts"]:
        keys = _fact_keys(fid, name, f)
        for k in keys:
            per_key.setdefault(k, {c: 0 for c in FACT_CLASSES})[f["licence_class"]] += 1
        t = by_text.setdefault(f["source"], {"keys": set(), "facts": 0})
        t["keys"] |= set(keys)
        t["facts"] += 1
    sources, blockers = [], []
    term_of = {}
    for k in sorted(per_key):
        rule = fact_rules.get(k)
        if rule is None:
            _fail("FACT_SOURCE_UNKNOWN", f"fact source {k!r} has no reviewed mapping to a terms record")
        if k not in fx["sources"]:
            _fail("FACT_SOURCE_UNDECLARED", f"fact source {k!r} is cited by facts but not declared in the report")
        rd = _rec_digest(fx["sources"][k])
        if rd not in rule["source_records"]:
            _fail("FACT_SOURCE_UNREVIEWED", f"fact source {k!r}: source record {rd} is not a reviewed record for "
                                            f"{rule['terms']}")
        trec = now.records.get(rule["terms"])
        if trec is None:
            _fail("UNKNOWN_TERMS", f"fact source {k!r}: unresolvable terms record {rule['terms']!r}")
        term_of[k] = rule["terms"]
        n = per_key[k]
        why = []
        if n["PRIVATE"] and k not in accepted:            # WEB-5: accepted keys (owner decision, reviewed entry)
            why.append(f"{n['PRIVATE']} facts have licence class PRIVATE")
        redis = (trec.get("permissions") or {}).get("redistribute_compiled")
        if redis is not None and redis not in GRANTS:
            why.append(f"{rule['terms']} grants redistribute_compiled {redis!r}")
        if n["OPEN"] and trec.get("fact_class") not in (None, "OPEN"):
            why.append(f"{rule['terms']} has fact_class {trec.get('fact_class')!r}")
        sources.append({"key": k, "terms": rule["terms"], "source_record": rd, "facts": n,
                        "distributable": not why})
        if why:
            blockers.append({"id": "NOT_DISTRIBUTABLE_FACTS_" + re.sub(r"[^A-Z0-9]+", "_", k.upper()), "key": k,
                             "terms": rule["terms"],
                             "text": f"Facade facts citing fact source {k!r} ({rule['terms']}) are not distributable: "
                                     + "; ".join(why) + "."})
    counted = {}
    credits = []
    for c in fx["credits"]:
        if not (isinstance(c, dict) and _text(c.get("source")) and isinstance(c.get("facts"), int)
                and c.get("licence_class") in FACT_CLASSES):
            _fail("FACTS_MALFORMED", "credit entries need source text, a fact count and a licence class")
        at = c.get("attribution") or []
        at = [at] if isinstance(at, str) else at
        if not (isinstance(at, list) and all(_text(a) for a in at)):
            _fail("FACTS_MALFORMED", f"credit {c['source']!r}: attribution must be text")
        t = by_text.get(c["source"])
        if t is None:
            _fail("FACT_CREDITS_INCONSISTENT", f"credit {c['source']!r} names no applied fact")
        counted[c["source"]] = counted.get(c["source"], 0) + c["facts"]
        credits.append({"source": c["source"], "keys": sorted(t["keys"]),
                        "terms": sorted({term_of[k] for k in t["keys"]}), "licence_class": c["licence_class"],
                        "facts": c["facts"], "attribution": sorted(set(at))})
    bad = sorted(s for s in by_text if counted.get(s) != by_text[s]["facts"])
    if bad:
        _fail("FACT_CREDITS_INCONSISTENT", f"applied facts and credit counts differ for {bad}")
    credits.sort(key=lambda c: (c["source"], c["licence_class"], c["facts"], c["attribution"]))
    return sources, credits, blockers


# ---- WEB-4: level sections from non-OPEN input files accepted by owner decision (research/places/web4/DESIGN_NOTES.md 2)
SECTIONS_PATH = Path(__file__).resolve().parent / "terms" / "level_sections.json"
_SHA = re.compile(r"sha256:[0-9a-f]{64}")


def _load_sections(path: Path) -> tuple:
    raw, doc = _json(Path(path), "SECTION_RULES_UNREADABLE")
    if doc.get("schema") != "o3e.level_sections" or doc.get("schema_version") != 1:
        _fail("SECTION_RULES_UNREADABLE", "unsupported level sections schema")
    out = {}
    for name, e in (doc.get("sections") or {}).items():
        src = e.get("sources") if isinstance(e, dict) else None
        if not (_text(e.get("style")) and _text(e.get("decision")) and isinstance(e.get("spec_sha256"), list)
                and e["spec_sha256"] and all(isinstance(d, str) and _SHA.fullmatch(d) for d in e["spec_sha256"])
                and isinstance(src, dict) and src and all(_section_source_ok(s) for s in src.values())):
            _fail("SECTION_RULES_UNREADABLE", f"section {name!r} needs style, decision, spec digests and sources")
        out[name] = e
    return canon.digest_bytes(raw), out


def _section_source_ok(s) -> bool:
    """a reviewed section source: a terms record + the report's attribution line (WEB-4), or (WEB-5) a source the report
    does not state (report_attribution null: always used with the pinned file), or an owner observation (no terms
    record, no licence text: a fixed credit only)."""
    if not isinstance(s, dict) or not (s.get("report_attribution") is None or _text(s["report_attribution"])):
        return False
    if s.get("photo_ref_prefix") is not None and not _text(s["photo_ref_prefix"]):
        return False
    if s.get("kind") == OWNER_OBSERVATION:
        return s.get("terms") is None and _text(s.get("credit")) and s.get("photo_ref_prefix") is None
    return s.get("kind") is None and _text(s.get("terms"))


OWNER_OBSERVATION = "owner_observation"


def _load_fact_accepts(path: Path) -> dict:
    """WEB-5: {fact-source key: reviewed acceptance entry} and {terms id: logo entry} of level_sections.json."""
    _, doc = _json(Path(path), "SECTION_RULES_UNREADABLE")
    acc = doc.get("fact_sources") or {}
    logos = doc.get("logos") or {}
    if not (isinstance(acc, dict) and isinstance(logos, dict)):
        _fail("SECTION_RULES_UNREADABLE", "fact_sources and logos must be objects")
    for k, e in acc.items():
        if not (isinstance(e, dict) and _text(e.get("terms")) and _text(e.get("decision"))):
            _fail("SECTION_RULES_UNREADABLE", f"accepted fact source {k!r} needs terms and decision")
    for t, e in logos.items():
        if not (isinstance(e, dict) and all(_text(e.get(f)) for f in ("file", "name", "href", "alt", "source"))
                and isinstance(e.get("sha256"), str) and _SHA.fullmatch(e["sha256"]) and _is_url(e["href"])
                and re.fullmatch(r"[a-z0-9_]+\.png", e["name"])):
            _fail("SECTION_RULES_UNREADABLE", f"logo of {t!r} needs file, sha256, name (*.png), href, alt, source")
    return acc, logos


def _section_get(report: dict, name: str):
    o, style = report, None
    for part in name.split("."):
        if not isinstance(o, dict) or part not in o:
            return None, None
        style = o.get("style") if _text(o.get("style")) else style
        o = o[part]
    if isinstance(o, dict) and _text(o.get("style")):
        style = o["style"]
    return o, style


def sections_from_report(report: dict, specs: dict) -> list:
    """WEB-4: the named build-report sections with their pinned input files read as data (no adapter import).
    specs: {section name: path of the input file the level was built with}; the file's sha256 must equal the
    report's spec_sha256 (fail closed SECTION_SPEC_CHANGED). -> [{name, style, licence_class, spec_sha256,
    attribution: [report lines], photos: [(ref, creator, date)]}] (photos: every {ref, creator} record of the file)."""
    out = []
    for name in sorted(specs):
        sec, style = _section_get(report, name)       # WEB-5: dotted names ("pavilions.facts"), style of the nearest level
        if not isinstance(sec, dict):
            _fail("SECTION_MISSING", f"the build report has no section {name!r}")
        try:
            raw = Path(specs[name]).read_bytes()
        except OSError:
            _fail("SECTION_SPEC_MISSING", f"section {name!r}: its input file cannot be read")
        dig = "sha256:" + hashlib.sha256(raw).hexdigest()
        stated = sec.get("spec_sha256") if "spec_sha256" in sec else sec.get("sha256")   # WEB-5: pavilions.facts: sha256
        if "sha256:" + str(stated) != dig:
            _fail("SECTION_SPEC_CHANGED", f"section {name!r}: the input file is not the one the level was built with")
        photos = set()

        def walk(o):
            if isinstance(o, dict):
                if _text(o.get("ref")) and _text(o.get("creator")):
                    photos.add((o["ref"], o["creator"], str(o.get("date") or "")))
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(json.loads(raw))
        at = sec.get("attribution") or []
        at = [at] if isinstance(at, str) else at
        if not (isinstance(at, list) and all(_text(a) for a in at)):
            _fail("SECTION_MALFORMED", f"section {name!r}: attribution lines must be text")
        # WEB-5: a section may state no lines; _sections then needs reviewed sources the report does not state
        out.append({"name": name, "style": style, "licence_class": sec.get("licence_class"),
                    "spec_sha256": dig, "attribution": sorted(set(at)), "photos": sorted(photos)})
    return out


def _sections(secs, srules, now: TermsRegistry):
    """-> (level_sections entries, {terms: [per-photo credit lines]}, blockers). Fail closed on anything unreviewed."""
    entries, credits, blockers = [], {}, []
    for s in secs:
        rule = srules.get(s["name"])
        if rule is None:
            _fail("SECTION_UNKNOWN", f"section {s['name']!r} has no reviewed entry in level_sections.json")
        if s["style"] != rule["style"] or s["spec_sha256"] not in rule["spec_sha256"]:
            _fail("SECTION_UNREVIEWED", f"section {s['name']!r}: style or input file is not a reviewed one")
        by_line = {v["report_attribution"]: k for k, v in rule["sources"].items() if v.get("report_attribution")}
        used = {k: v for k, v in rule["sources"].items() if v.get("report_attribution") is None}   # WEB-5: unstated
        if not s["attribution"] and not used:
            _fail("SECTION_MALFORMED", f"section {s['name']!r} states no attribution lines")
        for line in s["attribution"]:
            if line not in by_line:
                _fail("SECTION_SOURCE_UNMAPPED", f"section {s['name']!r}: attribution line {line!r} maps to no "
                                                 "reviewed source")
            used[by_line[line]] = rule["sources"][by_line[line]]
        by_prefix = {v["photo_ref_prefix"]: k for k, v in used.items() if v.get("photo_ref_prefix")}
        lines = {}
        for ref, creator, date in s["photos"]:
            k = next((k for p, k in by_prefix.items() if ref.startswith(p)), None)
            if k is None:
                _fail("SECTION_SOURCE_UNMAPPED", f"section {s['name']!r}: photo {ref!r} has no stated, reviewed source")
            pid = ref.split(":", 1)[1]
            lines.setdefault(used[k]["terms"], set()).add(
                f"{creator} (Mapillary image {pid}" + (f", captured {date})" if date else ")")
                if k == "mapillary" else f"{creator} ({ref})")
        srcs = []
        for k in sorted(used):
            if used[k].get("kind") == OWNER_OBSERVATION:      # WEB-5: owner decision, no terms record, no licence text
                srcs.append({"key": k, "terms": None, "kind": OWNER_OBSERVATION,
                             "report_attribution": used[k]["report_attribution"], "credits": [used[k]["credit"]],
                             "distributable": True})
                continue
            t = used[k]["terms"]
            trec = now.records.get(t)
            if trec is None:
                _fail("UNKNOWN_TERMS", f"section {s['name']!r}: unresolvable terms record {t!r}")
            redis = (trec.get("permissions") or {}).get("redistribute_compiled")
            ok = redis is None or redis in GRANTS
            if not ok:
                blockers.append({"id": "NOT_DISTRIBUTABLE_SECTION_" + re.sub(r"[^A-Z0-9]+", "_", s["name"].upper()),
                                 "key": k, "terms": t,
                                 "text": f"Level section {s['name']!r} uses {t}, which grants redistribute_compiled "
                                         f"{redis!r}."})
            credits.setdefault(t, set()).update(lines.get(t, set()))
            srcs.append({"key": k, "terms": t, "report_attribution": used[k]["report_attribution"],
                         "credits": sorted(lines.get(t, set())), "distributable": ok})
        entries.append({"name": s["name"], "style": s["style"], "licence_class": s["licence_class"],
                        "spec_sha256": s["spec_sha256"], "decision": rule["decision"], "use": rule.get("use", ""),
                        "sources": srcs})
    return entries, {t: sorted(v) for t, v in credits.items()}, blockers


def _collapse(strings, aliases) -> list:
    out = []
    for s in strings:
        s = aliases.get(s, s)
        if s not in out:
            out.append(s)
    return out


def build(release_dir, region_path, data_root, rules_path: Path = RULES_PATH, texture_sets=None,
          registry_path: Path = REGISTRY_PATH, snapshot_dir: Path = SNAPSHOT_DIR, facts=None,
          distributable: bool = False, sections=None, sections_path: Path = SECTIONS_PATH,
          accept_fact_sources=None) -> dict:
    """-> the attribution manifest document (without the text digest). Raises AttributionError.
    `texture_sets`: material sets an adapter applied on top of the release (build report texture_sets_used).
    `facts`: facts_from_report() of the level's build report (ATTR-4). `distributable`: refuse (NOT_DISTRIBUTABLE)
    when any content is not distributable; this never lifts the constant BLOCKED status.
    `sections` (WEB-4): sections_from_report() of report sections accepted by owner decision; each needs a reviewed
    entry in `sections_path` (pinned input file, every attribution line mapped to a terms record). None: unchanged.
    `accept_fact_sources` (WEB-5): facade fact-source keys whose PRIVATE facts are accepted by owner decision; each needs
    a reviewed `fact_sources` entry in `sections_path` naming the same terms record as the reviewed fact-source mapping,
    and that record must grant redistribute_compiled. None: unchanged (no new key in the manifest)."""
    release_dir, data_root = Path(release_dir), Path(data_root)
    try:
        chk = check_release(release_dir)
    except ReleaseIntegrityError as e:
        _fail("RELEASE_NOT_INTACT", str(e))
    man = chk["manifest"]
    _, region = _json(Path(region_path), "REGION_UNREADABLE")
    if region.get("name") != man.get("region"):
        _fail("REGION_MISMATCH", f"release is {man.get('region')!r}, config is {region.get('name')!r}")
    cfg = man.get("config") or {}
    now, then = _registries(cfg.get("terms_registry"), registry_path, snapshot_dir)
    registry = _Pinned(now, then)
    rules_digest, rules, reviewed, refs, fact_rules, aliases = _load_rules(rules_path)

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
        trec = registry.record(term)
        try:
            registry.check_product(sid, rec["digest"], name)
        except ProvenanceError as e:
            _fail("UNKNOWN_TERMS", str(e))
        if sc["licence_id"] != trec["licence_id"] and sc["licence_id"] not in trec.get("sidecar_licence_ids", []):
            _fail("LICENCE_MISMATCH", f"{name}: sidecar label {sc['licence_id']!r} != {trec['licence_id']}")
        up = _upstream(sc, data_root, trec, registry, name, set(), reviewed)
        if not _urls(sc) and not up:
            _fail("SOURCE_URL_MISSING", name)
        terms_of[key] = term
        sources[key] = {"name": name, "source_id": sid, "used_by": [use], "digest": rec["digest"],
                        "sidecar": rec["sidecar"],
                        "version": _version(sc), "urls": _urls(sc),
                        "retrieved": sc.get("retrieval_time_utc") or sc.get("downloaded_utc") or "unrecorded",
                        "terms": term, "attribution": sc["attribution"], "upstream": up}

    assets = _assets(texture_sets, rules, registry)
    fx = facts or {"report": None, "facts": [], "sources": {}, "credits": []}
    accepted = ()
    if accept_fact_sources is not None:
        acc_rules, _ = _load_fact_accepts(sections_path)
        accepted = tuple(sorted(set(accept_fact_sources)))
        for k in accepted:
            if k not in acc_rules:
                _fail("FACT_ACCEPT_UNKNOWN", f"fact source {k!r} has no reviewed acceptance in level_sections.json")
            if k not in fact_rules or fact_rules[k]["terms"] != acc_rules[k]["terms"]:
                _fail("FACT_ACCEPT_MISMATCH", f"fact source {k!r}: the acceptance names another terms record than the "
                                              "reviewed fact-source mapping")
    fact_sources, fact_credits, blockers = _facts(fx, fact_rules, now, accepted)
    sect_entries, sect_credits = None, {}
    if sections is not None:
        _, srules = _load_sections(sections_path)
        sect_entries, sect_credits, sblock = _sections(sections, srules, now)
        blockers += sblock
    if fx.get("release") is not None and fx["release"] != canon.hex_of(chk["manifest_digest"]):
        blockers.insert(0, {"id": "REPORT_RELEASE_MISMATCH", "key": "", "terms": "",
                            "text": f"The build report names release {str(fx['release'])[:16]}..., not this release; "
                                    "its facts and material sets are credited as given, but a distributable NOTICE "
                                    "needs the level rebuilt from this release."})

    # 2. what the delivered features and relations actually reference
    _, prov = _json(release_dir / "provenance.json", "PROVENANCE_UNREADABLE")
    declared_ids = {k[0] for k in sources}
    used_terms = set((man.get("terms") or {}).get("terms_used") or []) | set(terms_of.values()) | \
        {a["terms"] for a in assets}
    records = [o["provenance"] for f in prov.get("features") or [] for o in f["observations"]]
    records += [r["provenance"] for r in prov.get("relations") or []]
    for p in records:
        if p["source_id"] != DERIVED_SOURCE and p["source_id"] not in declared_ids:
            _fail("UNDECLARED_SOURCE", f"provenance source {p['source_id']!r} is not a declared input")
        if not p.get("terms"):
            _fail("UNKNOWN_TERMS", f"provenance of {p['source_id']} references no terms record")
        used_terms |= set(p["terms"])
    # facade-fact records the release does not read are answered by the current registry (the facts are a level
    # build input, not bound to the release's registry); a record the release also reads stays pinned
    fact_terms = {s["terms"] for s in fact_sources} | {x["terms"] for e in (sect_entries or []) for x in e["sources"]
                                                       if x["terms"] is not None}
    fact_only = fact_terms - used_terms
    used_terms |= fact_terms

    # 3. per terms record: licence + attribution rule
    mandatory, courtesy, unresolved, terms_out, notices, pins = set(), set(), {}, {}, [], {}
    for t in sorted(used_terms):
        trec = now.records[t] if t in fact_only else registry.record(t)
        pins[t] = _rec_digest(trec)
        perms = trec.get("permissions") or {}
        if trec.get("status") not in USABLE or (perms and perms.get("offline_compile") not in GRANTS):
            _fail("TERMS_NOT_USABLE", f"{t} has status {trec.get('status')!r} / offline_compile "
                                      f"{perms.get('offline_compile', 'unstated')!r}")
        rule = rules.get(t)
        if rule is None:
            _fail("NO_ATTRIBUTION_RULE", t)
        lics = _licences(trec["licence_id"], trec, t)
        req = list(trec.get("required_notices") or [])        # registry wording, carried verbatim and listed once
        must = [s for s in rule.get("mandatory") or [] if s not in req]
        cour = [s for s in rule.get("courtesy") or [] if s not in must]
        if _text(trec.get("attribution")) and trec["attribution"] not in must + cour:
            # the registry's own wording is preserved; required only where the record says attribution is required
            (must if trec.get("attribution_required") else cour).append(trec["attribution"])
        if (trec.get("attribution_required") or not all(x["free"] for x in lics)) and not must:
            _fail("NO_MANDATORY_ATTRIBUTION", t)
        mine = sorted({a["asset_id"] for a in assets if a["terms"] == t})
        must, cour = _expand(must, mine), _expand(cour, mine)
        users = [s for k, s in sources.items() if terms_of[k] == t]
        users += [s for s in sources.values() if t in registry.covering(s["source_id"]) and s not in users]
        if not users and not mine and t not in fact_terms and not trec.get("synthetic"):
            _fail("NO_SOURCE_FOR_TERMS", f"{t} is referenced but no declared input (with URL) is covered by it")
        mandatory |= set(must)
        courtesy |= set(cour)
        notices += [{"terms": t, "text": n} for n in req]
        cands = rule.get("licence_candidates") or {}
        terms_out[t] = {"publisher": rule["publisher"], "links": rule.get("links") or [], "mandatory": must,
                        "courtesy": cour, "required_notices": req, "status": trec["status"],
                        "licences": [dict(x, status="UNRESOLVED" if x["id"] in cands else "RECORDED",
                                          candidates=cands.get(x["id"], [x["id"]])) for x in lics]}
        for u in rule.get("unresolved") or []:
            unresolved[u["id"]] = {"id": u["id"], "text": u["text"], "terms": t}
        for i, d in enumerate(trec.get("pending_owner_decisions") or [], 1):
            uid = re.sub(r"[^A-Z0-9]+", "_", trec["terms_id"].upper()) + f"_OWNER_DECISION_{i}"
            unresolved[uid] = {"id": uid, "text": d, "terms": t}

    # 4. per source: sidecar attributions (preserved), AHN5 guard, upstream duties
    out_sources = []
    for key in sorted(sources):
        s = sources[key]
        term = terms_of[key]
        rule = rules[term]
        info = terms_out[term]
        required = bool(registry.record(term).get("attribution_required"))
        (mandatory if required else courtesy).add(s["attribution"])
        for e in [s] + list(_flatten(s["upstream"])):
            seen_text = " ".join([e.get("source_id", ""), e["version"], e["attribution"]] + e["urls"])
            if _AHN5.search(seen_text) and not rule.get("ahn5"):
                _fail("AHN5_ATTRIBUTION", f"{s['name']}: AHN5/6 data under {term}, which does not require its credit")
            if e is not s:
                (courtesy if all(x["free"] for x in e["licences"]) else mandatory).add(e["attribution"])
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
        lics = _licences(g["licence_id"], None, g["name"], refs)
        text = f"{g['name']}: {g['producer']} ({g['licence_id']})"
        (courtesy if all(x["free"] for x in lics) else mandatory).add(text)
        if "Kartverket" in g["producer"]:
            mandatory.add("©Kartverket")                      # owner directive: whenever Kartverket data contributes
        grids.append(dict({k: g[k] for k in ("name", "sha256", "licence_id", "producer", "url", "version")},
                          licences=lics))

    # 6. imagery measurements that live in marking values rather than in a declared input
    if "markings.json" in man["products"]:
        _, mk = _json(release_dir / "markings.json", "MARKINGS_UNREADABLE")
        if "MEASURED-ONE-ROAD" in json.dumps([mk.get("markings"), mk.get("lane_tables")]):
            unresolved["PDOK_ORTHO_MEASUREMENT"] = {
                "id": "PDOK_ORTHO_MEASUREMENT", "terms": "",
                "text": "Marking values were measured on PDOK aerial imagery (compiler/real/markings/SOURCES.md), "
                        "which has no terms record; its CC BY 4.0 status is not confirmed from a primary source and "
                        "whether a measured value carries an attribution duty is open."}

    # 7. facade facts of the level (ATTR-4): per-fact credits (e.g. photo creators) at the duty of their record
    for c in fact_credits:
        for t in c["terms"]:
            req = bool(now.records[t].get("attribution_required") if t in fact_only
                       else registry.record(t).get("attribution_required"))
            info = terms_out[t]
            for a in c["attribution"]:
                (mandatory if req else courtesy).add(a)
                if a not in info["mandatory"] + (info["courtesy"] if not req else []):
                    (info["mandatory"] if req else info["courtesy"]).append(a)
    for t, lines in sorted(sect_credits.items()):         # WEB-4: per-photo credits of accepted level sections
        req = bool(now.records[t].get("attribution_required") if t in fact_only
                   else registry.record(t).get("attribution_required"))
        info = terms_out[t]
        for a in lines:
            (mandatory if req else courtesy).add(a)
            if a not in info["mandatory"] + (info["courtesy"] if not req else []):
                (info["mandatory"] if req else info["courtesy"]).append(a)
    for t in sorted(used_terms):                          # EDIT-3: local-only terms (edit layers) never distribute
        trec = now.records[t] if t in fact_only else registry.record(t)
        if trec.get("local_only"):
            blockers.append({"id": "NOT_DISTRIBUTABLE_LOCAL_EDITS", "key": "", "terms": t,
                             "text": f"The release contains features from {t}, a local-only edit layer (contributor terms "
                                     "open; nothing is hosted or published without the owner's approval)."})
    if distributable and blockers:
        _fail("NOT_DISTRIBUTABLE", "; ".join(b["text"].rstrip(".") for b in blockers))

    # 8. reviewed aliases: one wording per credit; a wording keeps the strongest duty of any of its aliases. The
    # canonical wording must be one that a used record or its rule states (never invented by the alias table).
    stated = set()
    for t in used_terms:
        r, rl = (now.records[t] if t in fact_only else registry.record(t)), rules[t]
        stated |= {r.get("attribution")} | set(rl.get("mandatory") or []) | set(rl.get("courtesy") or [])
    for a in mandatory | courtesy:
        if a in aliases and aliases[a] not in stated:
            _fail("ALIAS_UNANCHORED", f"credit alias target {aliases[a]!r} is not stated by any used terms record")
    mandatory = set(_collapse(sorted(mandatory), aliases))
    courtesy = set(_collapse(sorted(courtesy), aliases))
    for info in terms_out.values():
        info["mandatory"] = _collapse(info["mandatory"], aliases)
        info["courtesy"] = [x for x in _collapse(info["courtesy"], aliases) if x not in info["mandatory"]]

    doc = {"schema": "o3e.attribution_manifest", "schema_version": 1, "region": man["region"],
            "release_manifest": chk["manifest_digest"], "terms_registry": now.digest,
            "release_terms_registry": then.digest, "terms_records": pins,
            "attribution_rules": rules_digest, "distribution_status": DISTRIBUTION_STATUS,
            "distribution_reason": DISTRIBUTION_REASON, "terms_used": sorted(used_terms), "terms": terms_out,
            "sources": out_sources, "assets": [dict(a, licences=terms_out[a["terms"]]["licences"]) for a in assets],
            "transformation_grids": grids, "mandatory_attribution": sorted(mandatory),
            "required_notices": notices,
            "courtesy_attribution": sorted(courtesy - mandatory),
            "modification_notice": "The source data has been modified: it was transformed, clipped, combined and "
                                   "meshed by the open3dearth compiler.",
            "unresolved": [unresolved[k] for k in sorted(unresolved)],
            "build_report": fx["report"], "fact_sources": fact_sources, "fact_credits": fact_credits,
            "distribution_blockers": blockers}
    if sect_entries is not None:
        doc["level_sections"] = sect_entries
    if accept_fact_sources is not None:                  # WEB-5
        acc_rules, _ = _load_fact_accepts(sections_path)
        doc["accepted_fact_sources"] = [{"key": k, "terms": acc_rules[k]["terms"], "decision": acc_rules[k]["decision"],
                                         "facts": next((f["facts"]["PRIVATE"] for f in fact_sources if f["key"] == k), 0)}
                                        for k in accepted]
    if sect_entries is not None or accept_fact_sources is not None:
        _, logos = _load_fact_accepts(sections_path)     # WEB-5: brand marks a used record's terms require (s.11)
        doc["logos"] = [dict(logos[t], terms=t) for t in sorted(used_terms) if t in logos]
    return doc


def render_text(doc: dict) -> bytes:
    lines = [f"Attribution and notices for region {doc['region']}", f"Release manifest: {doc['release_manifest']}",
             f"Distribution status: {doc['distribution_status']}. {doc['distribution_reason']}"]
    if doc["build_report"]:
        lines += [f"Level build report: {doc['build_report']}"]
    if doc["distribution_blockers"]:
        lines += ["", "NOT DISTRIBUTABLE (a distributable NOTICE is refused while any of these remain):"]
        lines += [f"  {b['id']}: {b['text']}" for b in doc["distribution_blockers"]]
    lines += ["", "Mandatory attribution:"]
    lines += [f"  {s}" for s in doc["mandatory_attribution"]]
    lines += ["", "Required notices (keep with every copy; anyone allowed to redistribute must be bound by them):"]
    lines += [f"  [{n['terms']}] {n['text']}" for n in doc["required_notices"]]
    lines += ["", "Courtesy attribution (not required):"] + [f"  {s}" for s in doc["courtesy_attribution"]]
    lines += ["", f"What changed: {doc['modification_notice']}", "", "Licences:"]
    lics = {(x["id"], x["name"], x["url"], x["status"]) for t in doc["terms"].values() for x in t["licences"]}
    lics |= {(x["id"], x["name"], x["url"], "RECORDED") for g in doc["transformation_grids"] for x in g["licences"]}
    lines += [f"  {i}: {n} {u}" + (" (UNRESOLVED)" if s == "UNRESOLVED" else "") for i, n, u, s in sorted(lics)]
    lines += ["", "By terms record:"]
    for t, info in sorted(doc["terms"].items()):
        lines += [f"  {info['publisher']} [{t}]"]
        lines += [f"    Licence: {x['name']} ({x['id']}) {x['url']}" for x in info["licences"]]
        lines += [f"    Credit (required): {s}" for s in info["mandatory"]]
        lines += [f"    Credit (courtesy): {s}" for s in info["courtesy"]]
        lines += [f"    Notice: {s}" for s in info["required_notices"]]
        lines += [f"    Link: {s}" for s in info["links"]]
    if doc["assets"]:
        lines += ["", "Material sets applied by the adapter:"]
        lines += [f"  {a['set']}: {a['asset_id']} {a['url']} [{a['terms']}]" for a in doc["assets"]]
    if doc["fact_sources"]:
        lines += ["", "Facade facts applied by the level (from its build report):"]
        for f in doc["fact_sources"]:
            lines += [f"  {f['key']} [{f['terms']}]: {f['facts']['OPEN']} OPEN, {f['facts']['PRIVATE']} PRIVATE facts"
                      + ("" if f["distributable"] else "; NOT DISTRIBUTABLE")]
        for c in doc["fact_credits"]:
            lines += [f"  {c['source']} ({c['licence_class']}, {c['facts']} facts) [{', '.join(c['terms'])}]"]
            lines += [f"    {a}" for a in c["attribution"]]
    for a in doc.get("accepted_fact_sources") or []:     # WEB-5
        lines += ["", f"Facade fact source {a['key']} [{a['terms']}]: {a['facts']} PRIVATE-class facts accepted: {a['decision']}"]
    for e in doc.get("level_sections") or []:
        lines += ["", f"Level section {e['name']} ({e['licence_class']} input file, accepted: {e['decision']}):"]
        for x in e["sources"]:
            lines += [f"  {x['report_attribution'] or '(not stated in the report; reviewed table)'} "
                      f"[{x['terms'] or x.get('kind')}]"] + [f"    {a}" for a in x["credits"]]
    lines += ["", "Unresolved:"] + [f"  {u['id']}: {u['text']}" for u in doc["unresolved"]]
    lines += ["", f"Sources, versions and URLs: {MANIFEST_NAME}"]
    return ("\n".join(lines) + "\n").encode()


def write(release_dir, region_path, data_root, out_dir, rules_path: Path = RULES_PATH, build_report=None,
          distributable: bool = False) -> dict:
    """Write ATTRIBUTION.txt then the JSON manifest (commit point, binds the text). A failed run leaves neither."""
    release_dir, out = Path(release_dir), Path(out_dir)
    if out.resolve().is_relative_to(release_dir.resolve()):
        _fail("OUTPUT_INSIDE_RELEASE", "the release directory is immutable; choose another output directory")
    mkdirs(out)
    for n in (MANIFEST_NAME, TEXT_NAME):
        (out / n).unlink(missing_ok=True)
    sets = facts = None
    if build_report:                                   # read once: the pinned digest is of the bytes credited
        loaded = _json(Path(build_report), "REPORT_UNREADABLE")
        sets = texture_sets_from_report(build_report, loaded[1])
        facts = facts_from_report(build_report, loaded)
    doc = build(release_dir, region_path, data_root, rules_path, texture_sets=sets, facts=facts,
                distributable=distributable)
    text = render_text(doc)
    doc["text_digest"] = canon.digest_bytes(text)
    atomic_write_bytes(out / TEXT_NAME, text)
    atomic_write_bytes(out / MANIFEST_NAME, canon.canonical_bytes(doc))
    return doc
