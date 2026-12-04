"""RUST-1 differential test: canonical encoding, digests, array_digest and identity (authority, fid, genesis, ledger
hash chain) Rust vs compiler/canon.py + compiler/identity.py. Documented divergences are tested and reported
separately (never silently skipped)."""
from __future__ import annotations

import json
import random
import re

import _common as H
import numpy as np

import o3e_native as N
from compiler import canon
from compiler import coordinates as C
from compiler import identity as I

A = H.args(__doc__)
R = random.Random(A.seed)
rng = np.random.default_rng(A.seed)
ck = H.Checker("canon+identity")
divergences: dict = {}


def py_canon(text: bytes):
    """Reference: what the compiler does with stored bytes (identity.from_bytes: json.loads(bytes)) + canon."""
    obj = json.loads(text)
    b = canon.canonical_bytes(obj)
    return b, canon.digest_obj(obj)


if A.mutate:
    def py_canon(text: bytes):                     # noqa: F811  WRONG reference: ASCII-escaping encoder
        obj = json.loads(text)
        canon._check(obj)
        b = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
        return b, canon.digest_bytes(b)

# ---- generators ---------------------------------------------------------------------------------------------------
POOLS = [list(map(chr, range(0x20, 0x7f))), list(map(chr, range(0, 0x20))) + ["\x7f", '"', "\\", "/"],
         ["\u00e9", "\u2028", "\u2029", "\ufeff", "\uffff", "\ufffd", "\u0300", "\u00a0"],
         [chr(0x1F600), chr(0x10000), chr(0x10FFFF), chr(0x1D11E)]]


def rstr(maxlen=12):
    out = []
    for _ in range(R.randrange(maxlen + 1)):
        p = R.random()
        if p < 0.6:
            out.append(R.choice(POOLS[0]))
        elif p < 0.75:
            out.append(R.choice(POOLS[1]))
        elif p < 0.85:
            out.append(R.choice(POOLS[2]))
        elif p < 0.92:
            out.append(R.choice(POOLS[3]))
        else:
            c = R.randrange(0x80, 0x110000)
            out.append(chr(c) if not 0xD800 <= c < 0xE000 else "x")
    return "".join(out)


INTS = [0, 1, -1, 2 ** 31, -(2 ** 31), 2 ** 53, 2 ** 53 + 1, 2 ** 63 - 1, -(2 ** 63), 2 ** 63, 2 ** 64, -(2 ** 64) - 1,
        10 ** 100, -(10 ** 100), int("9" * 4300), -int("9" * 4300)]
KEYS = ["a", "A", "a\x00", "ab", "\uffff", chr(0x10000), "\u00e9", "e\u0301", "", "z", "\x7f"]


def rval(depth=0):
    p = R.random()
    if depth > 5 or p < 0.45:
        q = R.random()
        if q < 0.1:
            return None
        if q < 0.2:
            return R.random() < 0.5
        if q < 0.5:
            return R.choice(INTS) if R.random() < 0.3 else R.randrange(-10 ** 6, 10 ** 6)
        return rstr()
    if p < 0.7:
        return [rval(depth + 1) for _ in range(R.randrange(5))]
    return {(R.choice(KEYS) if R.random() < 0.3 else rstr(6)): rval(depth + 1) for _ in range(R.randrange(6))}


def shuffled(o):
    if isinstance(o, dict):
        items = list(o.items())
        R.shuffle(items)
        return {k: shuffled(v) for k, v in items}
    if isinstance(o, list):
        return [shuffled(v) for v in o]
    return o


def texts_for(obj):
    """Several NON-canonical spellings of the same record (all must canonicalize identically)."""
    s = shuffled(obj)
    return [json.dumps(obj, ensure_ascii=False).encode("utf-8"), json.dumps(s, ensure_ascii=True).encode(),
            json.dumps(s, ensure_ascii=False, indent=R.choice([1, 2, "\t"])).encode("utf-8")]


def compare_texts(case, texts):
    nat = N.canonicalize_batch(texts)
    bad, ex = 0, None
    for t, (st, nb, nd) in zip(texts, nat):
        try:
            pb, pd = py_canon(t)
            pst = "OK"
        except Exception as e:  # noqa: BLE001
            pb = pd = None
            pst = "REJECT:" + H.category(e)
        ck.feed(st, nb, nd)
        ok = (st == "OK") == (pst == "OK") and nb == pb and nd == pd
        if not ok:
            bad += 1
            ex = ex or {"text": t[:120], "native": (st, nb and nb[:80], nd), "python": (pst, pb and pb[:80], pd)}
    ck.check(case, len(texts), bad, ex)
    return nat


# ---- 1. canonical encoding -----------------------------------------------------------------------------------------
recs = [rval() for _ in range(max(2000, A.n // 20))]
texts = [t for r in recs for t in texts_for(r)]
compare_texts("canonical.random_records", texts)
adv = [b"1.0", b"1e5", b"-1E-2", b"-0", b"0", b"NaN", b"Infinity", b"-Infinity", b"[1,2", b"01", b"[1,]", b"{,}",
       b'"\\ud800"', b'"\\udc00"', b'"\\ud800\\u0041"', b'"\\ud83d\\ude00"', b'"\\uD83D\\uDE00"', b'"\\u00E9\\u00e9"',
       b'{"a":1,"a":2}', b'{"b":1,"a":{"d":[],"c":{}}}', b' \t\n{}\r ', b'"a\x01b"', b'"\\x41"', b'"\\/"', b"[]", b"{}",
       b'""', b"null", b"true", b"false", b"tru", b"1" * 4300, b"1" * 4301, b"-" + b"1" * 4300, b"-" + b"1" * 4301,
       b"[" * 100 + b"]" * 100, b'"\xed\xa0\x80"', b'"\xed\xa0\xbd\xed\xb8\x80"', b'"\xff"', b'"\xc3\xa9"',
       b"1 2", b"", b" ", b'{"a" 1}', b'{1:2}', b"[1.5e3]", b"-", b"2.", b"2.e5", b".5", b"+1", b"0x10",
       '"\u2028\u2029\x7f"'.encode(), '{"\uffff":1,"\U00010000":2,"\u00e9":3}'.encode()]
compare_texts("canonical.adversarial", adv)
# documented divergences (Rust stricter): report both behaviours
for name, t in {"utf8_bom": b"\xef\xbb\xbf{}", "utf16_le": '{"a":1}'.encode("utf-16-le"),
                "utf32_be_bom": '{"a":1}'.encode("utf-32"), "depth_300": b"[" * 300 + b"]" * 300}.items():
    st = N.canonicalize_batch([t])[0][0]
    try:
        py_canon(t)
        pst = "OK"
    except Exception as e:  # noqa: BLE001
        pst = "REJECT:" + H.category(e)
    divergences[f"canonical.{name}"] = {"native": st, "python": pst}

# real records: frame records (digest == LocalFrame.digest)
for la, lo in ((60.39, 5.32), (0.0, 180.0), (-60.39, -174.68), (89.0, 0.0)):
    fr = C.frame_from_geodetic(la, lo, 0.0)
    (st, nb, nd), = N.canonicalize_batch([json.dumps(fr.to_record()).encode()])
    ck.eq("frame_record.digest", (st, nd), ("OK", fr.digest), (la, lo))

# ---- 2. digest_bytes (SHA-256 padding boundaries) -----------------------------------------------------------------
blobs = [bytes(R.getrandbits(8) for _ in range(n)) for n in list(range(0, 130)) + [1000, 4096, 65536, 1 << 20]]
nd = N.digest_bytes_batch(blobs)
ck.feed(nd)
bad = [i for i, b in enumerate(blobs) if nd[i] != canon.digest_bytes(b)]
ck.check("digest_bytes", len(blobs), len(bad), bad[:1])

# ---- 3. array_digest ----------------------------------------------------------------------------------------------
arrs = []
for dt in ("<i1", "<i2", "<i4", "<i8", "<u1", "<u2", "<u4", "<u8", ">i8", ">u4", ">i2"):
    info = np.iinfo(np.dtype(dt))
    for shape in ((0, 3), (7, 3), (1000, 3), (5,), (2, 3, 4), (), (0,)):
        a = rng.integers(info.min, info.max, size=shape, dtype=np.dtype(dt).newbyteorder("="), endpoint=True)
        arrs.append(np.asarray(a, dtype=dt))
arrs.append(np.asfortranarray(rng.integers(-5, 5, size=(4, 3))))
arrs.append(rng.integers(-5, 5, size=(10, 3))[::2])
bad, ex = 0, None
for a in arrs:
    n, p = H.run_both(lambda: N.array_digest(a), lambda: canon.array_digest(a))
    ck.feed(n)
    if n != p:
        bad += 1
        ex = ex or (a.dtype.str, a.shape, n, p)
ck.check("array_digest", len(arrs), bad, ex)
n, p = H.run_both(lambda: N.array_digest(np.zeros(3, bool)), lambda: canon.array_digest(np.zeros(3, bool)))
ck.eq("array_digest.reject_bool", isinstance(n, str), isinstance(p, str), (n, p))

# ---- 4. identity -----------------------------------------------------------------------------------------------------
ALPH = "abz09.-_A\n "
auths = ["o3e-default", "a", "0", "a.b-c", "a-", "-a", "a--b", "x" * 64, "x" * 65, "", "o3e\n", "o3e\n\n", "\no3e",
         "o3e-\n", "\u00e9"] + ["".join(R.choice(ALPH) for _ in range(R.randrange(0, 8))) for _ in range(5000)]
bad, ex = 0, None
for a in auths:
    py = bool(I.AUTHORITY_RE.match(a)) and len(a) <= 64
    nv = N.authority_valid(a)
    if nv != py:
        if a.endswith("\n") and py and not nv and N.authority_valid(a[:-1]):
            divergences.setdefault("authority.trailing_newline", {"python_accepts": [], "native": "rejects"})
            lst = divergences["authority.trailing_newline"]["python_accepts"]
            if repr(a) not in lst and len(lst) < 5:
                lst.append(repr(a))
            continue
        bad += 1
        ex = ex or (a, nv, py)
ck.check("authority_valid", len(auths), bad, ex)
try:
    led_nl = I.IdentityLedger("o3e\n")
    divergences["authority.trailing_newline"]["python_ledger_constructed"] = True
    divergences["authority.trailing_newline"]["python_fid_example"] = led_nl.format_fid(1)
except I.IdentityError:
    pass

valid_auths = [a for a in auths if N.authority_valid(a)][:300]
serials = [0, 1, 7, 9_999_999_999, 10_000_000_000, 2 ** 63 - 1, -1, -(2 ** 63)] + [R.randrange(1, 10 ** 12) for _ in range(50)]
bad = 0
for a in valid_auths:
    led = I.IdentityLedger(a)
    ck.eq("genesis_head", N.genesis_head(a), led.head, a)
    for s in R.sample(serials, 10):
        bad += N.format_fid(a, s) != led.format_fid(s)
ck.check("format_fid", len(valid_auths) * 10, bad)


def random_ledger(n_ops: int, auth: str) -> I.IdentityLedger:
    led = I.IdentityLedger(auth)
    led.reserve(R.randrange(2, 50), reason="hwm " + rstr(4))
    k = 0
    for _ in range(n_ops):
        act = [f for f, e in led.entries.items() if e["status"] == "active"]
        op = R.random()
        try:
            if op < 0.45 or len(act) < 3:
                k += 1
                led.create([("src", f"k{k}"), ("src2", rstr(3) or "x")][: R.randrange(1, 3)], reason=rstr(10) or "r")
            elif op < 0.6:
                k += 1
                led.add_alias(R.choice(act), ("src3", f"a{k}"), reason="alias \u00e9" + rstr(3))
            elif op < 0.7:
                f = R.choice(act)
                al = sorted(led.entries[f]["aliases"])
                led.select(f, al[0], reason="sel")
            elif op < 0.8:
                f = R.choice(act)
                al = sorted(led.entries[f]["aliases"])
                k += 2
                led.split(f, [al, [("src", f"s{k}")]], reason="split " + rstr(5))
            elif op < 0.9:
                ps = R.sample(act, 2)
                led.merge(ps, reason="merge", select=None)
            else:
                led.retire(R.choice(act), reason="retire\n\t" + rstr(5))
        except I.IdentityError:
            pass
    return led


bad_chain, n_chain = 0, 0
for i in range(40):
    led = random_ledger(R.randrange(0, 120), R.choice(valid_auths[:20]))
    raw = led.canonical_bytes()
    py_heads = [I.IdentityLedger(led.authority).head] + [canon.digest_obj(e) for e in led.events]
    for spelled in (raw, json.dumps(json.loads(raw), indent=1, ensure_ascii=True).encode()):
        n_chain += 1
        nh = N.ledger_chain(spelled)
        ck.feed(nh)
        if nh != py_heads or nh[-1] != led.head:
            bad_chain += 1
    if led.events:                                 # tamper one reason: both must refuse
        rec = json.loads(raw)
        j = R.randrange(len(rec["events"]))
        rec["events"][j]["reason"] += "!"
        t = json.dumps(rec).encode()
        n, p = H.run_both(lambda: N.ledger_chain(t), lambda: I.IdentityLedger.from_bytes(t))
        ck.eq("ledger.tampered_rejected", (isinstance(n, str), isinstance(p, str)), (True, True), (j, n, p))
ck.check("ledger.chain_heads", n_chain, bad_chain)

ck.notes.append({"documented_divergences": divergences})
if A.mutate:
    ck.results = {k: v for k, v in ck.results.items() if k in ("canonical.random_records",)}
    ck.eq("wrong_digest_fixture", N.genesis_head("o3e-default"),
          canon.digest_obj(["o3e.identity_ledger.genesis ", "o3e-default"]))
    raise SystemExit(ck.report(expect_mismatch=True))
raise SystemExit(ck.report())
