"""RUST-X: write the cross-platform determinism vector file. The `expected` column comes from the PYTHON reference
(compiler/*), never from Rust. Run from the repo root:  PYTHONPATH=. python -B tools/native/make_xvec.py OUT.tsv [--seed N]
Consumed by native/o3e-core/examples/xvec.rs (floats as 16-hex IEEE bit patterns; one case per line: op TAB input TAB expected)."""
from __future__ import annotations

import json
import random
import struct
import sys

import numpy as np

from compiler import canon
from compiler import coordinates as C
from compiler import identity as I
from compiler import ownership_exact as OX

seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else 20261204
R = random.Random(seed)
rng = np.random.default_rng(seed)
Q, KL = C.Q, 2 ** 40
LIM_M = KL * Q
lines: list = []


def fh(x) -> str:
    return struct.pack(">d", float(x)).hex()


def cat(exc) -> str:
    m = str(exc)
    for key, name in (("non-finite", "NON_FINITE"), ("not exactly representable", "NOT_REPRESENTABLE"),
                      ("outside strict domain", "OUT_OF_DOMAIN"), ("outside frame extent", "OUT_OF_EXTENT")):
        if key in m:
            return "ERR:" + name
    return "ERR:PYTHON:" + type(exc).__name__ + ":" + m[:60]


def run(fn):
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        return cat(e)


def emit(op, inp, exp):
    lines.append(f"{op}\t{inp}\t{exp}")


def ints(a):
    return " ".join(str(int(v)) for v in np.asarray(a).reshape(-1))


def fhs(a):
    return " ".join(fh(v) for v in np.asarray(a, np.float64).reshape(-1))


# ---- quantize ---------------------------------------------------------------------------------------------------
edge = [0.0, -0.0, 5e-324, -5e-324, Q / 2, -Q / 2, 1.5 * Q, -1.5 * Q, 2.5 * Q, -2.5 * Q, LIM_M - Q, -(LIM_M - Q),
        LIM_M - Q / 2, -(LIM_M - Q / 2), np.nextafter(LIM_M - Q / 2, 0), np.nextafter(-(LIM_M - Q / 2), 0), LIM_M, -LIM_M,
        1e300, -1e300, np.inf, -np.inf, np.nan, 2.0 ** 1000, 6378137.0, -6378137.0, 2.0 ** 52, 2.0 ** 53 + 2, 0.1, -0.1,
        1e-9, 123456.789, -4999999.999999999]
rows = [[v, 0.0, 0.0] for v in edge] + [[0.0, v, -v if np.isfinite(v) else v] for v in edge]
k = rng.integers(-KL + 2, KL - 2, size=3000)
for base in ((k + 0.5) * Q, np.nextafter((k + 0.5) * Q, np.inf), np.nextafter((k + 0.5) * Q, -np.inf)):   # exact ties
    rows += [[b, b, b] for b in base[:1000]]
rows += rng.uniform(-LIM_M, LIM_M, size=(3000, 3)).tolist() + rng.uniform(-1e3, 1e3, size=(3000, 3)).tolist()
pts = json.load(open("compiler/tests/fixtures_planetary/extremes.json"))["points"]
for name, (la, lo, hh) in sorted(pts.items()):
    rows.append(C.geodetic_to_ecef(np.array([la]), np.array([lo]), np.array([hh]))[0].tolist())
for r in rows:
    emit("Q", " ".join(fh(v) for v in r), run(lambda: "OK " + ints(C.quantize_ecef(np.array([r], np.float64)))))
for v in (0, 1, -1, 8388607, -8388607, 8388608, 2 ** 53 - 1, -(2 ** 53 - 1), 2 ** 53, -(2 ** 53), 2 ** 63 - 1, -(2 ** 63)):
    r = [v, 3, -5]
    emit("QI", " ".join(map(str, r)), run(lambda: "OK " + ints(C.quantize_ecef(np.array([r], np.int64)))))
for r in rng.integers(-8388607, 8388607, size=(500, 3)).tolist():
    emit("QI", " ".join(map(str, r)), run(lambda: "OK " + ints(C.quantize_ecef(np.array([r], np.int64)))))
# ---- dequantize -------------------------------------------------------------------------------------------------
dk = [[KL - 1, 0, 0], [-(KL - 1), 0, 0], [KL, 0, 0], [-KL, 0, 0], [2 ** 63 - 1, 0, 0], [-(2 ** 63), 0, 0], [0, 0, 0],
      [1, -1, 3]] + rng.integers(-KL + 1, KL, size=(3000, 3)).tolist()
for r in dk:
    emit("DQ", " ".join(map(str, r)), run(lambda: "OK " + fhs(C.dequantize_ecef(np.array([r], np.int64)))))

# ---- frames -----------------------------------------------------------------------------------------------------
frames = {"bergen": C.frame_from_geodetic(60.39, 5.32, 50.0), "eq00": C.frame_from_geodetic(0.0, 0.0, 0.0),
          "am": C.frame_from_geodetic(0.0, 180.0, 0.0), "am_neg": C.frame_from_geodetic(0.0, -180.0, 0.0),
          "antipode": C.frame_from_geodetic(-60.39, -174.68, 0.0), "pole89": C.frame_from_geodetic(89.0, 45.0, 0.0),
          "spole": C.frame_from_geodetic(-89.0, -135.0, 0.0), "everest": C.frame_from_geodetic(27.98, 86.92, 8848.0),
          "deep": C.frame_from_geodetic(-11.35, 142.2, -10994.0),
          "small": C.frame_from_geodetic(45.0, 7.0, 300.0, max_extent_mm=1)}
for i in range(12):
    frames[f"r{i}"] = C.frame_from_geodetic(float(rng.uniform(-89, 89)), float(rng.uniform(-180, 180)), float(rng.uniform(-400, 9000)))
f0 = frames["eq00"]
for d in (1, 2, 3):
    frames[f"eq00+{d}"] = C.LocalFrame(origin_q=(f0.origin_q[0], f0.origin_q[1] + d, f0.origin_q[2] - d), basis_hex=f0.basis_hex)
import math  # noqa: E402
for name, fr in sorted(frames.items()):
    fp = " ".join(map(str, fr.origin_q)) + " " + " ".join(fh(v) for v in fr.basis.reshape(-1)) + " " + str(fr.max_extent_mm)
    ext = fr.extent_m
    emit("FM", " ".join(fh(v) for v in fr.basis.reshape(-1)), "OK " + ints(OX.frame_matrix(fr)))
    locs = [[ext, -ext, ext], [float(np.nextafter(ext, np.inf)), 0.0, 0.0], [0.0, float("nan"), 0.0], [-0.0, 0.0, 0.0],
            [0.0, 0.0, float("inf")]] + rng.uniform(-ext, ext, size=(60, 3)).tolist()
    if name.startswith("eq00"):                       # exact ties on the absolute grid
        kt = rng.integers(-int(ext / Q) + 2, int(ext / Q) - 2, size=(80, 3))
        locs += ((kt + 0.5) * Q).tolist() + np.nextafter((kt + 0.5) * Q, np.inf).tolist() + (kt * Q).tolist()
    for l in locs:
        emit("L2E", fp + " " + " ".join(fh(v) for v in l), run(lambda: "OK " + ints(fr.local_to_ecef_q(np.array([l])))))
    o = np.array(fr.origin_q, np.int64)
    span = int(ext / Q)
    ks = [list(o), list(o + [span, 0, 0]), list(o + [0, 0, span + 2]), list(o + [-3 * span, 0, 0]), [KL, 0, 0]]
    ks += (o + rng.integers(-span, span + 1, size=(60, 3))).tolist()
    for kq in ks:
        kq = [int(v) for v in kq]
        emit("E2L", fp + " " + " ".join(map(str, kq)), run(lambda: "OK " + fhs(fr.ecef_q_to_local(np.array([kq], np.int64)))))
for v in list(range(0, 3000)) + [int(x) for x in rng.integers(0, 1_000_001, 3000)] + [999_999, 1_000_000, -1, -499, -500]:
    emit("MM", str(v), str(OX.mm_to_v(v)))

# ---- canonical encoding / digests -------------------------------------------------------------------------------
POOL = list(map(chr, range(0x20, 0x7f))) + ["\x00", "\x1f", "\x7f", "é", " ", " ", "﻿", "￿",
                                           "�", chr(0x1F600), chr(0x10000), chr(0x10FFFF)]


def rstr():
    return "".join(R.choice(POOL) for _ in range(R.randrange(0, 10)))


def rval(d=0):
    c = R.randrange(8 if d < 3 else 5)
    if c == 0: return None
    if c == 1: return R.choice([True, False])
    if c in (2, 3): return R.choice([0, 1, -1, 2 ** 31, -2 ** 63, 2 ** 63 - 1, R.randrange(-10 ** 12, 10 ** 12)])
    if c in (4, 5): return rstr()
    if c == 6: return [rval(d + 1) for _ in range(R.randrange(0, 4))]
    return {rstr(): rval(d + 1) for _ in range(R.randrange(0, 4))}


def shuffled(o):
    if isinstance(o, dict):
        it = list(o.items())
        R.shuffle(it)
        return {k_: shuffled(v) for k_, v in it}
    return [shuffled(x) for x in o] if isinstance(o, list) else o


def py_canon(text: bytes) -> str:
    try:
        obj = json.loads(text)
        b = canon.canonical_bytes(obj)
        return f"OK {b.hex()} {canon.digest_bytes(b)}"
    except Exception:  # noqa: BLE001
        return "ERR"


texts = []
for _ in range(500):
    o = rval()
    texts += [json.dumps(o, ensure_ascii=False).encode(), json.dumps(shuffled(o), ensure_ascii=True).encode(),
              json.dumps(shuffled(o), ensure_ascii=False, indent=2).encode()]
texts += [b"1.0", b"1e5", b"-0", b"0", b"NaN", b"Infinity", b"[1,2", b"01", b'"\\ud800"', b'"\\ud83d\\ude00"',
          b'{"a":1,"a":2}', b'{"b":1,"a":{"d":[],"c":{}}}', b' \t\n{}\r ', b'"a\x01b"', b'"\\/"', b"[]", b"{}", b"null",
          b"1" * 4300, b"-" + b"1" * 4300, b"[" * 100 + b"]" * 100, b'"\xed\xa0\x80"', b'"\xff"', b"1 2", b"", b"2.e5",
          '"  \x7f"'.encode(), '{"￿":1,"\U00010000":2,"é":3}'.encode()]
for t in texts:
    emit("CANON", t.hex(), py_canon(t))
for dt in ("i1", "u1", "i2", "u2", "i4", "u4", "i8", "u8"):
    info = np.iinfo(np.dtype(dt))
    for shape in ((), (0,), (1,), (7,), (3, 4), (2, 0, 5), (55,), (56,), (64,), (3, 3, 3)):
        a = np.array(rng.integers(info.min, info.max, size=shape, dtype=np.dtype(dt), endpoint=True), dtype=dt) if shape != () \
            else np.array(info.max, dtype=dt)
        le = np.ascontiguousarray(a, dtype=a.dtype.newbyteorder("<"))
        emit("ARR", f"{a.dtype.kind} {a.dtype.itemsize} {','.join(map(str, le.shape))} {le.tobytes().hex()}".rstrip(),
             canon.array_digest(a))
for n in list(range(0, 130)) + [1000, 4096]:
    d = bytes(R.randrange(256) for _ in range(n))
    emit("CANON", json.dumps(d.hex()).encode().hex(), py_canon(json.dumps(d.hex()).encode()))

# ---- identity chain ---------------------------------------------------------------------------------------------
auths = ["o3e", "o3e-default", "a", "x" * 30, "ab.cd", "A", "o3e_x", "", "-x", "o3e x", "a" * 200, "é", "o3e/"]
for a in auths:
    for s in (0, 1, 7, 9_999_999_999, 10_000_000_000, 2 ** 63 - 1, -1, -(2 ** 63)):
        def f():
            led = I.IdentityLedger(a)
            return f"OK {led.head} {led.format_fid(s)}"
        r_ = run(f)
        emit("AUTH", f"{a.encode().hex() or '-'} {s}", "ERR" if r_.startswith("ERR") else r_)


def rled(nops, auth):
    led = I.IdentityLedger(auth)
    led.reserve(R.randrange(2, 50), reason="hwm " + rstr())
    k_ = 0
    for _ in range(nops):
        act = [f for f, e in led.entries.items() if e["status"] == "active"]
        op = R.random()
        try:
            if op < 0.5 or len(act) < 3:
                k_ += 1
                led.create([("src", f"k{k_}")], reason=rstr() or "r")
            elif op < 0.7:
                k_ += 1
                led.add_alias(R.choice(act), ("src3", f"a{k_}"), reason="alias é" + rstr())
            elif op < 0.85:
                ps = R.sample(act, 2)
                led.merge(ps, reason="merge", select=None)
            else:
                led.retire(R.choice(act), reason="retire\n\t" + rstr())
        except I.IdentityError:
            pass
    return led


for i in range(24):
    led = rled(R.randrange(0, 40), R.choice(["o3e", "o3e-default", "a.b"]))
    raw = led.canonical_bytes()
    heads = [I.IdentityLedger(led.authority).head] + [canon.digest_obj(e) for e in led.events]
    assert heads[-1] == led.head
    for spelled in (raw, json.dumps(json.loads(raw), indent=1, ensure_ascii=True).encode()):
        emit("LEDGER", spelled.hex(), "OK " + " ".join(heads))
    if led.events:
        rec = json.loads(raw)
        rec["events"][R.randrange(len(rec["events"]))]["reason"] += "!"
        t = json.dumps(rec).encode()
        emit("LEDGER", t.hex(), "ERR")
        try:
            I.IdentityLedger.from_bytes(t)
            raise SystemExit("tampered ledger accepted by Python reference")
        except I.IdentityError:
            pass

# ---- exact predicates (Python gate: filtered float path with exact Python-int fallback) --------------------------
VL = 2 ** 45
pol = OX.DEFAULT_POLICY


def clip(t):
    return np.clip(t, -VL + 1, VL - 1).astype(np.int64)


def tris(k_, scale, off=0):
    o = rng.integers(-off, off + 1, size=(k_, 1, 3)) if off else 0
    return clip(o + rng.integers(-scale, scale + 1, size=(k_, 3, 3)))


def near_deg(k_):
    p = rng.integers(-VL // 2, VL // 2, size=(k_, 1, 3))
    d = rng.integers(-2 ** 20, 2 ** 20, size=(k_, 1, 3))
    m = rng.integers(1, 2 ** 20, size=(k_, 2, 1))
    t = np.concatenate([p, p + m[:, :1] * d, p + m[:, 1:] * d], axis=1)
    t[:, 2, :2] += rng.integers(-1, 2, size=(k_, 2))
    return clip(t)


SA, SB = [], []
for a_, b_ in ((tris(150, 2 ** 20, 2 ** 30), tris(150, 2 ** 20, 2 ** 30)), (tris(150, 2 ** 43), tris(150, 2 ** 43)),
               (tris(150, 2 ** 6, 2 ** 44), tris(150, 2 ** 6, 2 ** 44)), (near_deg(150), near_deg(150))):
    SA.append(a_)
    SB.append(b_)
base = tris(40, 2 ** 25, 2 ** 40)
oa, ob = [], []
for T in base:
    for B in (T.copy(), T[[1, 2, 0]], T[[0, 2, 1]], T + [0, 0, pol.t_v], T - [0, 0, pol.t_v], T + [0, 0, pol.t_v + 1],
              T + [0, 0, pol.t_v - 1], np.stack([T[0], T[1], T[0] * 2 - T[2]]), np.stack([T[0], T[0] + (T[0] - T[1]), T[0] + (T[0] - T[2])]),
              np.stack([T[0], T[1], T[0] + 2 * (T[1] - T[0])]), T * 0 + T[0]):
        oa.append(T)
        ob.append(clip(B))
ext = np.array([[-VL + 1, -VL + 1, -VL + 1], [VL - 1, -VL + 1, VL - 1], [-VL + 1, VL - 1, VL - 1]])
oa += [ext, ext]
ob += [-ext, ext[[0, 2, 1]]]
SA.append(np.stack(oa).astype(np.int64))
SB.append(np.stack(ob).astype(np.int64))
A_, B_ = np.concatenate(SA), np.concatenate(SB)
n = len(A_)
nz = OX._filtered(lambda ns, T: OX._expr_nonzero(ns, T), n, A_)
orn = OX._filtered(lambda ns, T: [OX._orient(ns, T[:, 0], T[:, 1], T[:, 2])], n, A_)
ors = OX._filtered(lambda ns, X, Y: OX._expr_orients(ns, X, Y), n, A_, B_)
SG = {-1: "-", 0: "0", 1: "+"}
for tv in (pol.t_v, 0, 1):
    hs = OX._filtered(lambda ns, X, Y: OX._expr_heights(ns, X, Y, np.full(len(X), tv, np.int64)), n, A_, B_)
    TA, okA = OX._ccw(A_, {}, "c")
    TB, okB = OX._ccw(B_, {}, "c")
    ok = okA & okB
    cls = np.full(n, -1, np.int8)
    cls[ok] = OX._classify(TA[ok], TB[ok], tv, {})[0]
    for i in range(n):
        s = lambda col: "".join(SG[int(x)] for x in col)  # noqa: E731
        emit("PRED", ints(A_[i]) + " " + ints(B_[i]) + f" {tv}",
             f"nz={s(nz[:, i])} or={s(orn[:, i])} orients={s(ors[:, i])} heights={s(hs[:, i])} cls={int(cls[i])}")

with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as fo:
    fo.write("\n".join(lines) + "\n")
ops = {}
for l_ in lines:
    ops[l_.split("\t", 1)[0]] = ops.get(l_.split("\t", 1)[0], 0) + 1
print(json.dumps({"seed": seed, "lines": len(lines), "ops": ops}))
