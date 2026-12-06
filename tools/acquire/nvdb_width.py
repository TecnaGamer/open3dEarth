#!/usr/bin/env python3
"""TERR-3-W: acquire NVDB road-width objects for the Bergen slice bbox (public Les API, no account, no key).

Run:  nice -n 19 $PY -I -B tools/acquire/nvdb_width.py --out <NEW EMPTY DIR>

Writes ONLY into --out (which must not exist or must be empty) and never overwrites anything. Files:
  datakatalog_vegobjekttype_{583,838,293}.json   object type definitions (attribute ids / units / description)
  datakatalog_versjon.json                       data catalogue version
  openapi_vegobjekter.json                       Les API OpenAPI document (version + licence statement)
  statistikk_*.json                              object counts / lengths (slice bbox, municipality 4601, KV in 4601)
  vegobjekter_{583,838}.json                     whole objects whose bbox intersects the slice bbox
                                                 (inkluder=metadata,egenskaper,lokasjon; no geometry; sorted by id)
  probe_<street>_{583,838}.json                  objects stedfestet on the veglenkesekvenser of the worst over-limit streets (see PROBES)
  provenance.json                                sidecar: URL/query list, retrieval time UTC, selected response headers,
                                                 bytes, sha256 per file, licence, budget accounting
Query semantics (verified against the live OpenAPI document): `kartutsnitt` compares the bounding box of the object
with the window, so the result may contain objects (long ones) mostly outside the slice; linking to slice road
segments is done afterwards by linear reference (tools/eval/nvdb_width_coverage.py).
Constraints: stdlib only; 1 request thread; >= 1 s between requests; generic UA + X-Client; hard budget 100 MB;
downloaded content is untrusted data (parsed with json only, nothing executed).
"""
import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

CLIENT = "open3dearth-research-client"
BASE = "https://nvdbapiles.atlas.vegvesen.no"
BBOX = (-31670.0, 6733100.0, -30670.0, 6734100.0)  # EPSG:25833 (UTM33) xmin,ymin,xmax,ymax, same slice as acquire_bergen.py
SRID = "EPSG_5973"                                  # as acquire_bergen.py (UTM33 + NN2000); only affects returned geometry
TYPES_DATA = (583, 838)
TYPES_DEF = (583, 838, 293)
TYPES_STAT = (583, 838, 293, 982, 647, 616, 241, 48, 953)
# verification probes: width objects stedfestet on the veglenkesekvenser of the worst TERR-3a over-limit streets (ids taken from
# raw/nvdb/bergen_slice1/veglenkesekvenser_segmentert.json by NVDB `adresse`), independent of the bbox filter. Kalfarveien contains
# 805748 (FV585, known to carry 583 objects) as positive control.
PROBES = {"forskjonnelsen": (755468, 755469, 761855, 761856, 761857, 3716491), "fjellveien": (755456, 761813, 761814, 761815, 761816, 802427),
          "ovre_kalfarlien": (756417, 756418, 756419, 762727, 762728), "byfjellene": (772261, 772267),
          "ole_irgens_vei": (755997, 762332, 762333), "control_805748_fv585": (805748,)}
BUDGET = 100 * 10**6
RATE_S = 1.0
HDR_KEEP = ("date", "etag", "x-service-name", "x-ratelimit-remaining", "content-type")
LICENCE = {
    "id": "NLOD-2.0 (project record, docs/DATA_LICENSING.md); the Les API OpenAPI info.license field states NLOD 1.0 "
          "(https://data.norge.no/nlod/no/1.0): the discrepancy is recorded, both are open licences requiring attribution",
    "attribution": "Contains data from NVDB, Statens vegvesen (NLOD)",
    "url": "https://data.norge.no/nlod/en/2.0",
}

_last = [0.0]
STATE = {"bytes": 0, "requests": 0}
LOG = []


def utcnow():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get(path_query):
    wait = RATE_S - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    url = BASE + path_query
    req = urllib.request.Request(url, headers={"User-Agent": CLIENT, "X-Client": CLIENT, "Accept": "application/json"})
    for a in range(3):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read()
                hdr = {k.lower(): v for k, v in r.headers.items()}
                STATE["bytes"] += len(body)
                STATE["requests"] += 1
                if STATE["bytes"] > BUDGET:
                    raise RuntimeError("network budget exceeded")
                return url, body, {k: hdr[k] for k in HDR_KEEP if k in hdr}, utcnow()
        except (urllib.error.URLError, TimeoutError):
            if a == 2:
                raise
            time.sleep(5 * (a + 1))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def put(out, name, body, requests, note=""):
    p = os.path.join(out, name)
    if os.path.exists(p):
        raise FileExistsError(p)
    with open(p, "wb") as f:
        f.write(body)
    LOG.append({"file": name, "bytes": len(body), "sha256": sha(body), "requests": requests, "note": note})
    print("wrote", name, len(body))


def single(out, name, path_query, note=""):
    url, body, hdr, t = get(path_query)
    json.loads(body)  # must parse (untrusted data, parsed only)
    put(out, name, body, [{"url": url, "retrieved_utc": t, "headers": hdr}], note)


def objects(out, ty, bbox_str):
    q = urllib.parse.urlencode(dict(kartutsnitt=bbox_str, srid=SRID, inkluder="metadata,egenskaper,lokasjon", antall=1000), safe=",")
    nxt = f"/vegobjekter/{ty}?{q}"
    reqs, objs = [], {}
    meta = None
    while nxt:
        url, body, hdr, t = get(nxt)
        d = json.loads(body)
        reqs.append({"url": url, "retrieved_utc": t, "headers": hdr, "returned": (d.get("metadata") or {}).get("returned", (d.get("metadata") or {}).get("returnert"))})
        for o in d.get("objekter", []):
            objs[(o["id"], o["metadata"].get("versjon"))] = o
        n = (d.get("metadata") or {}).get("neste")
        nxt = n["href"][len(BASE):] if n and d.get("objekter") else None
        meta = d.get("metadata")
    ordered = [objs[k] for k in sorted(objs, key=lambda k: (k[0], k[1] or 0))]
    body = json.dumps({"vegobjekttype": ty, "kartutsnitt_epsg25833": list(BBOX), "srid_param": SRID,
                       "note": "whole objects whose bounding box intersects kartutsnitt; sorted by (id, versjon)",
                       "objekter": ordered}, ensure_ascii=False, sort_keys=True).encode()
    put(out, f"vegobjekter_{ty}.json", body, reqs, f"{len(ordered)} objects")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="new or empty directory; the only place written to")
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    if os.path.exists(out) and (not os.path.isdir(out) or os.listdir(out)):
        sys.exit("refusing: --out must not exist or must be an empty directory")
    os.makedirs(out, exist_ok=True)
    bb = ",".join(str(int(v)) for v in BBOX)
    single(out, "datakatalog_versjon.json", "/datakatalog/api/v1/versjon", "data catalogue version (no API version header exists on data responses)")
    single(out, "openapi_vegobjekter.json", "/api-docs/vegobjekter", "OpenAPI document of the Vegobjekter group (info.version, info.license)")
    for t in TYPES_DEF:
        single(out, f"datakatalog_vegobjekttype_{t}.json", f"/datakatalog/api/v1/vegobjekttyper/{t}")
    for t in TYPES_STAT:
        q = urllib.parse.urlencode(dict(kartutsnitt=bb, srid=SRID), safe=",")
        single(out, f"statistikk_slice_{t}.json", f"/vegobjekter/{t}/statistikk?{q}", "count/length of whole objects intersecting the slice bbox")
    for t in (583, 838):
        single(out, f"statistikk_kommune4601_{t}.json", f"/vegobjekter/{t}/statistikk?kommune=4601", "municipality Bergen, all roads")
        single(out, f"statistikk_kommune4601_KV_{t}.json", f"/vegobjekter/{t}/statistikk?kommune=4601&vegsystemreferanse=KV", "municipality Bergen, municipal roads (vegkategori K)")
    for t in TYPES_DATA:
        objects(out, t, bb)
    for nm, ids in PROBES.items():
        for t in TYPES_DATA:
            q = urllib.parse.urlencode(dict(veglenkesekvens=",".join(map(str, ids)), inkluder="metadata,egenskaper,lokasjon", antall=1000), safe=",")
            single(out, f"probe_{nm}_{t}.json", f"/vegobjekter/{t}?{q}", f"verification probe by veglenkesekvens {ids}")
    prov = {"task": "TERR-3-W", "script": "tools/acquire/nvdb_width.py", "endpoint_base": BASE,
            "api": "NVDB Les API v4 (OpenAPI info.version v4; responses carry no version header; catalogue version in datakatalog_versjon.json)",
            "bbox_epsg25833": list(BBOX), "srid_param": SRID, "retrieval_finished_utc": utcnow(), "licence": LICENCE,
            "network": {"requests": STATE["requests"], "bytes": STATE["bytes"], "budget_bytes": BUDGET},
            "client": CLIENT, "files": LOG}
    with open(os.path.join(out, "provenance.json"), "w") as f:
        json.dump(prov, f, indent=1, ensure_ascii=False, sort_keys=True)
    print("done", STATE)


if __name__ == "__main__":
    main()
