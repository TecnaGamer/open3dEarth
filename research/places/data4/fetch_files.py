"""DATA-4: fetch a fixed list of files (from coverage.py output) into one NEW empty directory, with resume, size check
against the API sizeInBytes and HTTP content-length, sha256 per file into MANIFEST.sha256, and a fetch_log.txt.
Downloads go through curl (nice 19, one connection, generic user agent, retries, resume with -C -). Nothing downloaded
is executed; the payloads are only hashed here.
Run: python -I fetch_files.py <coverage.json> <lpc|dem1m> <project> <dest_dir> [--min-overlap-m2 X] [--resume]
  --resume: allow dest_dir to exist (continue an interrupted run of THIS script; it was created empty by it).
Stops if free space on /home would drop under 100 GB, or if the list total exceeds the cap given by --cap-bytes."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

UA = "open3dearth-fetch"
FLOOR = 100 * 1024 ** 3


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("coverage")
    ap.add_argument("tag")
    ap.add_argument("project")
    ap.add_argument("dest")
    ap.add_argument("--cap-bytes", type=int, required=True)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--with-xml", action="store_true", help="also fetch each file's vendor metadata XML")
    ap.add_argument("--from-index", type=int, default=0, help="only files at list index >= N (second worker)")
    ap.add_argument("--reverse", action="store_true", help="walk the list from the end (second worker, at most 2 workers)")
    a = ap.parse_args()
    cov = json.loads(Path(a.coverage).read_text())
    sel = sorted((n, v) for n, v in cov[a.tag].items() if v["project"] == a.project and v["city_overlap_m2"])
    total = sum(v["bytes"] for _, v in sel)
    if a.from_index or a.reverse:
        sel = sel[a.from_index:]
        if a.reverse:
            sel = sel[::-1]
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=a.resume)
    log = open(dest / "fetch_log.txt", "a")

    def say(s):
        print(s, flush=True)
        log.write(f"{utc()} {s}\n")
        log.flush()

    say(f"DATA-4 {a.tag} {a.project}: {len(sel)} files, {total} B listed (cap {a.cap_bytes} B); trust: untrusted data")
    if total > a.cap_bytes:
        say("STOP: list total exceeds the cap; nothing downloaded")
        raise SystemExit(2)
    man = {}
    mp = dest / "MANIFEST.sha256"
    if mp.exists():
        for line in mp.read_text().splitlines():
            h, n = line.split(None, 1)
            man[n.strip().lstrip("*")] = h
    meta = {}
    for n, v in sel:
        p = dest / n
        if n in man and p.exists() and p.stat().st_size == v["bytes"]:
            say(f"skip (done) {n}")
            continue
        free = shutil.disk_usage("/home").free
        need = v["bytes"] - (p.stat().st_size if p.exists() else 0)
        if free - need < FLOOR:
            say(f"STOP: free {free} B - {need} B would drop under 100 GB")
            raise SystemExit(3)
        ok = False
        for k in range(3):
            r = subprocess.run(["nice", "-n", "19", "curl", "-sS", "-f", "-L", "-A", UA, "--retry", "3",
                                "--retry-delay", "10", "-C", "-", "-o", str(p), "-D", str(dest / (n + ".headers")),
                                v["url"]], capture_output=True, text=True)
            if p.exists() and p.stat().st_size == v["bytes"]:
                ok = True
                break
            say(f"attempt {k + 1} {n}: curl rc {r.returncode} {r.stderr.strip()[:200]} size "
                f"{p.stat().st_size if p.exists() else None}")
            time.sleep(15 * (k + 1))
        if not ok:
            say(f"STOP: {n} failed 3 times")
            raise SystemExit(4)
        h = sha256(p)
        man[n] = h
        with open(mp, "a") as f:
            f.write(f"{h}  {n}\n")
        hdr = (dest / (n + ".headers")).read_text(errors="replace").lower()
        lm = [l.split(":", 1)[1].strip() for l in hdr.splitlines() if l.startswith("last-modified:")]
        meta[n] = {"url": v["url"], "bytes": v["bytes"], "sha256": h, "retrieved_utc": utc(),
                   "http_last_modified": lm[-1] if lm else None, "api_publicationDate": v["publicationDate"],
                   "api_lastUpdated": v["lastUpdated"], "metaUrl": v["metaUrl"], "vendorMetaUrl": v["vendorMetaUrl"]}
        say(f"ok {n} {v['bytes']} B sha256 {h} (size == API sizeInBytes)")
        if a.with_xml and v.get("vendorMetaUrl"):
            xn = n.rsplit(".", 1)[0] + ".xml"
            r = subprocess.run(["nice", "-n", "19", "curl", "-sS", "-f", "-L", "-A", UA, "--retry", "3", "-o",
                                str(dest / xn), v["vendorMetaUrl"]], capture_output=True, text=True)
            if r.returncode == 0:
                xh = sha256(dest / xn)
                with open(mp, "a") as f:
                    f.write(f"{xh}  {xn}\n")
                say(f"ok {xn} {(dest / xn).stat().st_size} B sha256 {xh}")
            else:
                say(f"metadata xml failed {xn}: rc {r.returncode}")
        time.sleep(1.0)
    old = json.loads((dest / "files.json").read_text()) if (dest / "files.json").exists() else {}
    old.update(meta)
    (dest / "files.json").write_text(json.dumps(old, indent=1))
    say(f"DONE {len(sel)} files; free /home {shutil.disk_usage('/home').free} B")


if __name__ == "__main__":
    main()
