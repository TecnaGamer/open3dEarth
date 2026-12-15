"""DATA-2: the Baltimore city OSM extract as small sequential Overpass tile requests (owner decision 2026-12-15: about 16
tiles, merged by element id; est 0.35-0.7 GB, hard cap 3 GB). Same query shape as the DATA-1 city query
(downloads/city-stage1/osm/query.txt): tagged nodes, every way, every relation, `out body geom` (ways carry tags, the node-id
list and inline geometry; relations carry members with geometry) - what compiler/real/sources_no.load_osm, kerb_osm,
markings and assets/furniture read (no reader needs untagged nodes; checked 2026-12-15).
Etiquette: one connection, sequential, >= 10 s between requests, /api/status read before each request and the server's slot
signal obeyed, exponential backoff on 429/502/503/504 and on network errors (max 6 tries per tile), a generic User-Agent.
A tile whose run hits a server runtime error (timeout / out of memory remark) or two gateway timeouts is split into 4.
Responses are untrusted data: written to disk and parsed as JSON only, never executed.
Run: python -I fetch_osm_tiles.py <dest_dir> [--endpoint URL] [--grid 4]   (rerun = resume: done tiles are re-hashed)"""
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BBOX = (-76.72423, 39.18302, -76.51674, 39.3841)           # w s e n, from downloads/city-stage1/osm/MANIFEST.json
UA = {"User-Agent": "osm-tile-fetch/1.0 (non-commercial research; sequential, small tiles)"}
CAP_BYTES = 3 * 1024 ** 3
GAP_S = 10.0
MAX_TRIES = 6
BACKOFF0_S = 30.0
RETRY_HTTP = {429, 502, 503, 504}
MAX_DEPTH = 2
LICENCE = ("ODbL-1.0 https://opendatacommons.org/licenses/odbl/1-0/ ; (c) OpenStreetMap contributors "
           "https://www.openstreetmap.org/copyright (registry org.osm)")
_last = [0.0]


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def query(s, w, n, e):
    b = f"{s:.6f},{w:.6f},{n:.6f},{e:.6f}"
    return (f"[out:json][timeout:240][maxsize:536870912];(node({b})(if:count_tags()>0);way({b});relation({b}););"
            f"out body geom;")


def tiles(grid):
    w, s, e, n = BBOX
    dx, dy = (e - w) / grid, (n - s) / grid
    out = []
    for j in range(grid):
        for i in range(grid):
            out.append((f"t{i}{j}", (round(w + i * dx, 6), round(s + j * dy, 6), round(w + (i + 1) * dx, 6),
                                     round(s + (j + 1) * dy, 6))))
    return out


def split(name, bb):
    w, s, e, n = bb
    mx, my = round((w + e) / 2, 6), round((s + n) / 2, 6)
    return [(f"{name}_0", (w, s, mx, my)), (f"{name}_1", (mx, s, e, my)), (f"{name}_2", (w, my, mx, n)),
            (f"{name}_3", (mx, my, e, n))]


def pace():
    wait = GAP_S - (time.monotonic() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.monotonic()


def status(ep, log):
    """-> seconds to wait before a slot (0 = available now), or None if the status page could not be read"""
    url = ep.rsplit("/", 1)[0] + "/status"
    pace()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            txt = r.read(20000).decode("utf-8", "replace")
    except Exception as ex:                                        # noqa: BLE001 (advisory; the request decides)
        log(f"  status: {type(ex).__name__} {getattr(ex, 'code', '')}")
        return None
    if re.search(r"\d+ slots? available now", txt):
        return 0
    ws = [int(x) for x in re.findall(r"in (\d+) seconds", txt)]
    log("  status: " + " | ".join(ln for ln in txt.splitlines() if "slot" in ln.lower() or "rate limit" in ln.lower())[:300])
    return min(ws) + 2 if ws else 0


def post(ep, q):
    pace()
    data = urllib.parse.urlencode({"data": q}).encode()
    req = urllib.request.Request(ep, data=data, headers=UA)
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=420) as r:
            return r.status, r.read(), dict(r.headers.items()), time.monotonic() - t0
    except urllib.error.HTTPError as ex:
        return ex.code, ex.read()[:4000], dict(ex.headers.items()), time.monotonic() - t0


def main(dest, ep="https://overpass-api.de/api/interpreter", grid=4):
    dest = Path(dest)
    mp = dest / "MANIFEST.json"
    if mp.is_file():
        man = json.loads(mp.read_text())
    else:
        dest.mkdir(parents=False, exist_ok=False)                 # own NEW empty directory
        man = {"task": "DATA-2", "source": "osm", "approval": "owner decision 2026-12-15 (~16 sequential Overpass tiles, "
               "hard cap 3 GB)", "trust": "untrusted data; parse only with python -I", "licence": LICENCE,
               "credit": "(c) OpenStreetMap contributors, ODbL 1.0", "bbox_wgs84_w_s_e_n": list(BBOX),
               "bbox_basis": "DATA-1 osm MANIFEST (city frame_box_mm + osm_margin_m 500, EPSG:6347 -> 4326, outward)",
               "grid": grid, "user_agent": UA["User-Agent"], "etiquette": f"sequential, >= {GAP_S} s between requests, "
               f"/api/status slot signal, backoff {BACKOFF0_S} s doubling on {sorted(RETRY_HTTP)}, max {MAX_TRIES} tries",
               "started_utc": utc(), "tiles": {}, "attempts": []}
    logf = open(dest.parent / "osm_tiles_fetch_log.txt", "a")

    def log(m):
        line = f"{utc()} {m}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    def save():
        tmp = mp.with_suffix(".tmp")
        tmp.write_text(json.dumps(man, indent=1))
        tmp.replace(mp)

    todo = list(tiles(grid))
    total = sum(t.get("bytes", 0) for t in man["tiles"].values() if t.get("status") == "ok")
    while todo:
        name, bb = todo.pop(0)
        rec = man["tiles"].get(name)
        if rec and rec.get("status") == "ok":
            p = dest / rec["file"]
            if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == rec["sha256"]:
                continue
            log(f"{name}: recorded ok but file missing/changed: refetch")
        if rec and rec.get("status") == "split":
            todo[0:0] = split(name, bb)
            continue
        depth = name.count("_")
        q = query(bb[1], bb[0], bb[3], bb[2])
        (dest / f"{name}.query.txt").write_text(q)
        tries, gw_timeouts, wait = 0, 0, BACKOFF0_S
        while True:
            tries += 1
            st = status(ep, log)
            if st:
                log(f"{name}: slot signal: wait {st} s")
                time.sleep(min(st, 900))
            log(f"{name}: try {tries} POST {ep} bbox {bb}")
            try:
                code, body, hdr, dt = post(ep, q)
            except Exception as ex:                                # noqa: BLE001 (network error: back off, retry)
                code, body, hdr, dt = None, f"{type(ex).__name__}: {ex}".encode(), {}, 0.0
            att = {"tile": name, "utc": utc(), "endpoint": ep, "http": code, "bytes": len(body), "seconds": round(dt, 1)}
            ok, why = False, ""
            if code == 200:
                try:
                    d = json.loads(body)
                    rem = d.get("remark", "")
                    if "error" in rem.lower():
                        why = "remark: " + rem[:300]
                    elif not isinstance(d.get("elements"), list):
                        why = "no elements list"
                    else:
                        ok = True
                except ValueError as ex:
                    why = f"json: {ex}"
            else:
                why = f"http {code}: " + body[:200].decode("utf-8", "replace").replace("\n", " ")
            att["result"] = "ok" if ok else why
            man["attempts"].append(att)
            if ok:
                f = f"{name}.json"
                (dest / f).write_bytes(body)
                cnt = {}
                for el in d["elements"]:
                    cnt[el["type"]] = cnt.get(el["type"], 0) + 1
                man["tiles"][name] = {"status": "ok", "file": f, "query_file": f"{name}.query.txt", "query": q,
                                      "url": f"{ep} (POST data=query)", "bbox_wgs84_w_s_e_n": list(bb),
                                      "retrieved_utc": utc(), "http_status": code, "bytes": len(body),
                                      "sha256": hashlib.sha256(body).hexdigest(), "seconds": round(dt, 1),
                                      "elements": cnt, "osm3s": d.get("osm3s"), "generator": d.get("generator"),
                                      "http_headers": {k: v for k, v in hdr.items() if k.lower() != "set-cookie"}}
                total += len(body)
                save()
                log(f"{name}: OK {len(body) / 1e6:.1f} MB {cnt} in {dt:.0f} s; total {total / 1e6:.1f} MB")
                del d
                if total > CAP_BYTES:
                    log("STOP: total above the 3 GB hard cap (report instead)")
                    man["status"] = "STOPPED above 3 GB cap"
                    save()
                    raise SystemExit(3)
                break
            log(f"{name}: FAIL {why} ({dt:.0f} s)")
            (dest / "last_error_response.txt").write_bytes(body[:4000])
            if code == 504:
                gw_timeouts += 1
            runtime = code == 200 and "remark" in why and ("timeout" in why.lower() or "memory" in why.lower())
            if (runtime or gw_timeouts >= 2) and depth < MAX_DEPTH:
                log(f"{name}: split into 4 ({'runtime remark' if runtime else '2 gateway timeouts'})")
                man["tiles"][name] = {"status": "split", "bbox_wgs84_w_s_e_n": list(bb), "reason": why[:300],
                                      "utc": utc()}
                save()
                todo[0:0] = split(name, bb)
                break
            if tries >= MAX_TRIES:
                man["tiles"][name] = {"status": "failed", "bbox_wgs84_w_s_e_n": list(bb), "last": why[:300], "utc": utc()}
                man["status"] = f"FAILED at {name} after {MAX_TRIES} tries on {ep}"
                save()
                log(man["status"])
                raise SystemExit(2)
            save()
            if code is not None and code not in RETRY_HTTP and code != 200:
                log(f"{name}: http {code} not retryable: stop")
                raise SystemExit(4)
            log(f"{name}: backoff {wait:.0f} s")
            time.sleep(wait)
            wait *= 2
    man["finished_utc"] = utc()
    man["status"] = "ALL TILES OK"
    man["data_bytes"] = total
    save()
    log(f"DONE {len([t for t in man['tiles'].values() if t['status'] == 'ok'])} tiles, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    a = sys.argv[1:]
    ep = a[a.index("--endpoint") + 1] if "--endpoint" in a else "https://overpass-api.de/api/interpreter"
    g = int(a[a.index("--grid") + 1]) if "--grid" in a else 4
    main(a[0], ep, g)
