"""RUST-1 differential test: coordinates (quantize/dequantize, frame transforms, frame matrix, mm_to_v) Rust vs
compiler/coordinates.py + ownership_exact helpers (read-only imports). Geodetic tooling: tolerance report only."""
from __future__ import annotations

import json

import _common as H
import numpy as np

import o3e_native as N
from compiler import coordinates as C
from compiler import ownership_exact as OX

A = H.args(__doc__)
rng = np.random.default_rng(A.seed)
ck = H.Checker("coords")
Q, KL = C.Q, 2 ** 40
LIM_M = KL * Q                                     # 2^23 m


def py_quant(x):
    return C.quantize_ecef(x)


if A.mutate:
    def py_quant(x):                               # noqa: F811  WRONG reference: round half away from zero
        r = np.trunc(x / Q + np.copysign(0.5, x))
        if not np.all(np.abs(r) < KL):
            raise C.PrecisionError("outside strict domain")
        return r.astype(np.int64)


def per_row(case, xs, nfn, pfn):
    """Adversarial rows one by one: value AND accept/reject category must agree."""
    bad = 0
    ex = None
    for x in xs:
        n, p = H.run_both(lambda: nfn(x), lambda: pfn(x))
        ck.feed(n)
        if not H.same(n, p):
            bad += 1
            ex = ex or {"input": x.tolist(), "native": n if isinstance(n, str) else n.tolist(),
                        "python": p if isinstance(p, str) else p.tolist()}
    ck.check(case, len(xs), bad, ex)


# ---- 1. quantize_ecef ---------------------------------------------------------------------------------------------
k = rng.integers(-KL + 2, KL - 2, size=A.n)
rand = np.concatenate([rng.uniform(-LIM_M, LIM_M, size=(A.n, 3)),
                       rng.uniform(-1e3, 1e3, size=(A.n // 4, 3)),
                       ((k + 0.5) * Q).reshape(-1, 1).repeat(3, 1),                       # exact ties
                       np.nextafter((k + 0.5) * Q, np.inf).reshape(-1, 1).repeat(3, 1),
                       np.nextafter((k + 0.5) * Q, -np.inf).reshape(-1, 1).repeat(3, 1)])
rand = rand[: (len(rand) // 3) * 3] if rand.ndim == 1 else rand
nat, ref = N.quantize_ecef(rand), py_quant(rand)
ck.feed(nat)
ck.eq_arrays("quantize.random+ties", nat, ref, rand)

edge = [0.0, -0.0, 5e-324, -5e-324, Q / 2, -Q / 2, 1.5 * Q, -1.5 * Q, 2.5 * Q, -2.5 * Q, LIM_M - Q, -(LIM_M - Q),
        LIM_M - Q / 2, -(LIM_M - Q / 2), np.nextafter(LIM_M - Q / 2, 0), np.nextafter(-(LIM_M - Q / 2), 0),
        LIM_M, -LIM_M, 1e300, -1e300, np.inf, -np.inf, np.nan, 2.0 ** 1000, 6378137.0, -6378137.0]
xs = [np.array([[v, 0.0, 0.0]]) for v in edge] + [np.array([[0.0, 0.0, v]]) for v in edge]
# planetary fixtures (compiler/tests/fixtures_planetary/extremes.json): ECEF from the PYTHON tooling (same inputs)
pts = json.load(open(f"{H.ROOT}/compiler/tests/fixtures_planetary/extremes.json"))["points"]
for name, (la, lo, hh) in sorted(pts.items()):
    xs.append(C.geodetic_to_ecef(np.array([la]), np.array([lo]), np.array([hh])))
per_row("quantize.adversarial+fixtures", xs, N.quantize_ecef, py_quant)
# whole-batch fail-closed: one bad row poisons the batch in both
for bad_v in (np.nan, np.inf, LIM_M):
    b = rand[:1000].copy()
    b[500, 1] = bad_v
    per_row("quantize.poisoned_batch", [b], N.quantize_ecef, py_quant)
# int64 ingress path (|v| < 2^53 representability, then domain)
ints = [np.array([[v, 0, 0]], np.int64) for v in (0, 1, -1, 8388607, -8388607, 8388608, 2 ** 53 - 1, -(2 ** 53 - 1),
                                                  2 ** 53, -(2 ** 53), 2 ** 63 - 1, -(2 ** 63))]
ints.append(rng.integers(-8388607, 8388607, size=(1000, 3)))
per_row("quantize.int64_ingress", ints, N.quantize_ecef, py_quant)

# ---- 2. dequantize ------------------------------------------------------------------------------------------------
kk = rng.integers(-KL + 1, KL, size=(A.n, 3))
nat, ref = N.dequantize_ecef(kk), C.dequantize_ecef(kk)
ck.feed(nat)
ck.eq_arrays("dequantize.random", nat, ref, kk)
per_row("dequantize.edges", [np.array([[v, 0, 0]], np.int64) for v in
                             (KL - 1, -(KL - 1), KL, -KL, 2 ** 63 - 1, -(2 ** 63), 0)],
        N.dequantize_ecef, C.dequantize_ecef)

# ---- 3. frames ----------------------------------------------------------------------------------------------------
frames = {"bergen": C.frame_from_geodetic(60.39, 5.32, 50.0), "equator_0_0": C.frame_from_geodetic(0.0, 0.0, 0.0),
          "antimeridian": C.frame_from_geodetic(0.0, 180.0, 0.0),
          "antimeridian_neg": C.frame_from_geodetic(0.0, -180.0, 0.0),
          "antipode_bergen": C.frame_from_geodetic(-60.39, -174.68, 0.0),
          "near_pole_89": C.frame_from_geodetic(89.0, 45.0, 0.0), "near_spole": C.frame_from_geodetic(-89.0, -135.0, 0.0),
          "high_9km": C.frame_from_geodetic(27.98, 86.92, 8848.0), "deep": C.frame_from_geodetic(-11.35, 142.2, -10994.0),
          "small_extent": C.frame_from_geodetic(45.0, 7.0, 300.0, max_extent_mm=1)}
for i in range(20):
    frames[f"random{i}"] = C.frame_from_geodetic(float(rng.uniform(-89, 89)), float(rng.uniform(-180, 180)),
                                                 float(rng.uniform(-400, 9000)))
# origin-parity variants of the axis-aligned frame (exact ties exercise round-half-even on the ABSOLUTE grid)
f0 = frames["equator_0_0"]
for d in (1, 2, 3):
    frames[f"equator_0_0_origin+{d}"] = C.LocalFrame(origin_q=(f0.origin_q[0], f0.origin_q[1] + d, f0.origin_q[2] - d),
                                                     basis_hex=f0.basis_hex)
for fname, fr in sorted(frames.items()):
    ext = fr.extent_m
    loc = rng.uniform(-ext, ext, size=(A.n // 10, 3))
    if fname.startswith("equator_0_0"):
        kt = rng.integers(-int(ext / Q) + 2, int(ext / Q) - 2, size=(A.n // 10, 3))
        loc = np.concatenate([loc, (kt + 0.5) * Q, np.nextafter((kt + 0.5) * Q, np.inf), kt * Q])
    nat, ref = N.local_to_ecef_q(fr, loc), fr.local_to_ecef_q(loc)
    ck.feed(nat)
    ck.eq_arrays(f"local_to_ecef_q.{fname}", nat, ref, loc)
    nat2, ref2 = N.ecef_q_to_local(fr, ref), fr.ecef_q_to_local(ref)
    ck.feed(nat2)
    ck.eq_arrays(f"ecef_q_to_local.{fname}", nat2, ref2, ref)
    edge_rows = [np.array([[ext, -ext, ext]]), np.array([[np.nextafter(ext, np.inf), 0.0, 0.0]]),
                 np.array([[0.0, np.nan, 0.0]]), np.array([[-0.0, 0.0, 0.0]]), np.zeros((0, 3))]
    per_row("local_to_ecef_q.edges", edge_rows, lambda x: N.local_to_ecef_q(fr, x), fr.local_to_ecef_q)
    o = np.array(fr.origin_q, np.int64)
    span = int(ext / Q)
    q_edges = [o.reshape(1, 3), (o + np.array([span, 0, 0])).reshape(1, 3), (o + np.array([0, 0, span + 2])).reshape(1, 3),
               (o + np.array([-3 * span, 0, 0])).reshape(1, 3), np.array([[KL, 0, 0]], np.int64), np.zeros((0, 3), np.int64)]
    per_row("ecef_q_to_local.edges", q_edges, lambda x: N.ecef_q_to_local(fr, x), fr.ecef_q_to_local)
    # ownership gate helpers (read-only): M = rint(2^12 basis)
    nm, pm = N.frame_matrix(fr.basis), OX.frame_matrix(fr)
    ck.feed(nm)
    ck.eq_arrays("frame_matrix", nm, pm)

# ---- 4. mm_to_v ---------------------------------------------------------------------------------------------------
vals = list(range(0, 20001)) + [int(v) for v in rng.integers(0, 1_000_001, 20000)] + [999_999, 1_000_000, -1, -499, -500]
bad = [(v, N.mm_to_v(v), OX.mm_to_v(v)) for v in vals if N.mm_to_v(v) != OX.mm_to_v(v)]
ck.check("mm_to_v", len(vals), len(bad), bad[:1])

# ---- 5. geodetic tooling: tolerance only (libm transcendentals; never authoritative) ---------------------------------
lat = np.concatenate([rng.uniform(-90, 90, A.n // 10), [90.0, -90.0, 0.0, 0.0, 60.39, -60.39]])
lon = np.concatenate([rng.uniform(-180, 180, A.n // 10), [0.0, 0.0, 180.0, -180.0, 5.32, -174.68]])
hh = np.concatenate([rng.uniform(-11000, 1e7, A.n // 10), [0.0, 1e7, 0.0, 4e5, 50.0, 0.0]])
ne, pe = N.geodetic_to_ecef(lat, lon, hh), C.geodetic_to_ecef(lat, lon, hh)
d_ecef = float(np.max(np.abs(ne - pe)))
ng, pg = N.ecef_to_geodetic(pe), C.ecef_to_geodetic(pe)
dg = np.abs(ng - pg)
ck.note(f"geodetic_to_ecef: {int(np.all(ne == pe, axis=1).sum())}/{len(lat)} rows bit-identical, max |diff| "
        f"{d_ecef:.3e} m (tolerance contract 1e-6 m; libm-dependent, frame tooling only)")
ck.note(f"ecef_to_geodetic: {int(np.all(ng == pg, axis=1).sum())}/{len(lat)} rows bit-identical, max |dlat| "
        f"{dg[:, 0].max():.3e} deg, max |dlon| {dg[:, 1].max():.3e} deg, max |dh| {dg[:, 2].max():.3e} m")
ck.check("geodetic_to_ecef.tolerance_1e-6m", len(lat), int((np.abs(ne - pe) > 1e-6).any(axis=1).sum()))
ck.check("ecef_to_geodetic.tolerance", len(lat), int(((dg[:, :2] > 1e-11).any(axis=1) | (dg[:, 2] > 1e-6)).sum()))

if A.mutate:
    # keep only the cases the mutant must break, plus a corrupted-fixture check
    keep = {k: v for k, v in ck.results.items() if k in ("quantize.random+ties", "quantize.adversarial+fixtures")}
    ck.results = keep
    good = N.quantize_ecef(np.array([[1.0, 2.0, 3.0]]))
    wrong_fixture = good.copy()
    wrong_fixture[0, 2] += 1                       # deliberately wrong expected value
    ck.eq_arrays("corrupted_fixture", good, wrong_fixture)
    raise SystemExit(ck.report(expect_mismatch=True))
raise SystemExit(ck.report())
