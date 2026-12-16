"""DATA-4: fetch the still-missing files of a coverage.py list from the USGS Requester Pays bucket (usgs-lidar) into
the SAME directory the free fetch (fetch_files.py) uses, with the same checks: size == API sizeInBytes, sha256 into
MANIFEST.sha256, a line in fetch_log.txt. Nothing downloaded is executed; payloads are only hashed here.
Run: python -I fetch_s3.py <coverage.json> <lpc> <project> <dest_dir> --profile P --cap-bytes N [--with-xml]
Only files that are not already complete (in MANIFEST and right size) are fetched. The list is the same filter as
fetch_files.py (project and city_overlap_m2). Stops if free space on /home would drop under 100 GB, if the bytes to
fetch exceed --cap-bytes, or if one file fails 3 times. Never print or store credentials: the aws CLI profile holds
them, this script only names the profile.
Requester Pays: the caller pays transfer (estimate: USD 0.09 per GB after the free monthly allowance; PUBLISHED by AWS,
not verified here) and request fees (negligible)."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

FLOOR = 100 * 1024 ** 3
BUCKET = "usgs-lidar"
REGION = "us-west-2"
UA = "open3dearth-fetch"


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def list_bucket(profile, prefix):
    r = subprocess.run(["aws", "s3api", "list-objects-v2", "--bucket", BUCKET, "--request-payer", "requester",
                        "--region", REGION, "--profile", profile, "--prefix", prefix, "--query",
                        "Contents[].[Key,Size]", "--output", "text"], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("list failed: " + r.stderr.strip()[:300])
    out = {}
    for line in r.stdout.splitlines():
        k, sz = line.split()
        out[k.rsplit("/", 1)[-1]] = (k, int(sz))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("coverage")
    ap.add_argument("tag")
    ap.add_argument("project")
    ap.add_argument("dest")
    ap.add_argument("--profile", required=True)
    ap.add_argument("--cap-bytes", type=int, required=True)
    ap.add_argument("--with-xml", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cov = json.loads(Path(a.coverage).read_text())
    sel = sorted((n, v) for n, v in cov[a.tag].items() if v["project"] == a.project and v["city_overlap_m2"])
    dest = Path(a.dest)
    dest.mkdir(parents=True, exist_ok=True)
    log = open(dest / "fetch_log.txt", "a")

    def say(s):
        print(s, flush=True)
        log.write(f"{utc()} {s}\n")
        log.flush()

    bucket = list_bucket(a.profile, f"Projects/{a.project}/")
    mp = dest / "MANIFEST.sha256"
    man = {}
    if mp.exists():
        for line in mp.read_text().splitlines():
            h, n = line.split(None, 1)
            man[n.strip().lstrip("*")] = h
    todo = []
    for n, v in sel:
        p = dest / n
        if n in man and p.exists() and p.stat().st_size == v["bytes"]:
            continue
        if n not in bucket or bucket[n][1] != v["bytes"]:
            say(f"STOP: {n} not in bucket or bucket size != API size")
            raise SystemExit(2)
        todo.append((n, v))
    need = sum(v["bytes"] for _, v in todo)
    say(f"DATA-4 S3 {a.project}: {len(sel)} listed, {len(todo)} to fetch, {need} B (cap {a.cap_bytes} B); "
        f"estimated transfer fee at 0.09 USD/GB: {need / 1e9 * 0.09:.2f} USD (upper bound, free allowance ignored)")
    if need > a.cap_bytes or a.dry_run:
        if need > a.cap_bytes:
            say("STOP: bytes to fetch exceed the cap; nothing downloaded")
        raise SystemExit(0 if a.dry_run else 3)
    meta = {}
    done_bytes = 0
    for n, v in todo:
        p = dest / n
        tmp = dest / (n + ".s3part")
        free = shutil.disk_usage("/home").free
        if free - v["bytes"] < FLOOR:
            say(f"STOP: free {free} B - {v['bytes']} B would drop under 100 GB")
            raise SystemExit(4)
        ok = False
        for k in range(3):
            if tmp.exists():
                tmp.unlink()
            r = subprocess.run(["nice", "-n", "19", "aws", "s3api", "get-object", "--bucket", BUCKET, "--key",
                                bucket[n][0], "--request-payer", "requester", "--region", REGION, "--profile",
                                a.profile, str(tmp)], capture_output=True, text=True)
            if r.returncode == 0 and tmp.exists() and tmp.stat().st_size == v["bytes"]:
                ok = True
                break
            say(f"attempt {k + 1} {n}: aws rc {r.returncode} {r.stderr.strip()[:200]} size "
                f"{tmp.stat().st_size if tmp.exists() else None}")
            time.sleep(10 * (k + 1))
        if not ok:
            say(f"STOP: {n} failed 3 times")
            raise SystemExit(5)
        if p.exists():
            p.unlink()
        os.replace(tmp, p)
        h = sha256(p)
        man[n] = h
        with open(mp, "a") as f:
            f.write(f"{h}  {n}\n")
        meta[n] = {"source": f"s3://{BUCKET}/{bucket[n][0]}", "bytes": v["bytes"], "sha256": h,
                   "retrieved_utc": utc(), "api_publicationDate": v["publicationDate"],
                   "api_lastUpdated": v["lastUpdated"], "metaUrl": v["metaUrl"], "vendorMetaUrl": v["vendorMetaUrl"]}
        done_bytes += v["bytes"]
        say(f"ok {n} {v['bytes']} B sha256 {h} (size == API sizeInBytes; via S3; total {done_bytes} B)")
        xn = n.rsplit(".", 1)[0] + ".xml"
        if a.with_xml and v.get("vendorMetaUrl") and xn not in man:
            r = subprocess.run(["nice", "-n", "19", "curl", "-sS", "-f", "-L", "-A", UA, "--retry", "3", "-o",
                                str(dest / xn), v["vendorMetaUrl"]], capture_output=True, text=True)
            if r.returncode == 0:
                xh = sha256(dest / xn)
                man[xn] = xh
                with open(mp, "a") as f:
                    f.write(f"{xh}  {xn}\n")
                say(f"ok {xn} {(dest / xn).stat().st_size} B sha256 {xh}")
            else:
                say(f"metadata xml failed {xn}: rc {r.returncode}")
    fj = dest / "files_s3.json"
    old = json.loads(fj.read_text()) if fj.exists() else {}
    old.update(meta)
    fj.write_text(json.dumps(old, indent=1))
    say(f"DONE {len(todo)} files via S3; free /home {shutil.disk_usage('/home').free} B")


if __name__ == "__main__":
    main()
