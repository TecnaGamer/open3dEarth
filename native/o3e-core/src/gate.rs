//! RUST-2: batch pair-classification kernels of the ownership gate (compiler/ownership_exact.py), used as an OPT-IN
//! CROSS-CHECK. The Python gate stays authoritative; every result here must equal the Python reference per pair.
//!
//! Design (one mechanism): a float64 filter with a rigorous absolute error bound (the same FE arithmetic as the Python
//! gate: same formulas, same IEEE operation order), decided signs are certified (|v| > e or e == 0); any pair with an
//! uncertified sign needed for its decision is re-evaluated EXACTLY in 512-bit integers (`predicates::W`). 2-D
//! orientation needs no filter: |difference| < 2^46, so a product is < 2^92 and the i128 value is exact.
//! Pair classes mirror `_classify`: 0 none, 1 conflict, 2 up, 3 down; triangles must already be CCW in (u,w) (the
//! gate's `_ccw` step); the kernels take V coordinates |v| < 2^45 (checked), never gather or copy triangles.
//! Work is split into contiguous chunks over `nthreads` scoped threads; every element is independent, so the output
//! does not depend on the thread count.

use crate::predicates::{self as pr, Tri, W};
use crate::Status;
use std::ops::{Add, Mul, Sub};

const U: f64 = 1.1102230246251565e-16; // 2^-53, unit roundoff of binary64

/// float64 value with a rigorous absolute error bound (Python class FE, identical formulas).
#[derive(Clone, Copy)]
pub struct FE {
    pub(crate) v: f64,
    pub(crate) e: f64,
}

impl Add for FE {
    type Output = FE;
    #[inline]
    fn add(self, o: FE) -> FE {
        let v = self.v + o.v;
        FE { v, e: (self.e + o.e + 2.0 * U * v.abs()) * (1.0 + 4.0 * U) }
    }
}
impl Sub for FE {
    type Output = FE;
    #[inline]
    fn sub(self, o: FE) -> FE {
        let v = self.v - o.v;
        FE { v, e: (self.e + o.e + 2.0 * U * v.abs()) * (1.0 + 4.0 * U) }
    }
}
impl Mul for FE {
    type Output = FE;
    #[inline]
    fn mul(self, o: FE) -> FE {
        let v = self.v * o.v;
        FE { v, e: (self.v.abs() * o.e + o.v.abs() * self.e + self.e * o.e + 2.0 * U * v.abs()) * (1.0 + 8.0 * U) }
    }
}

/// Number system the geometry expressions are written in once: filtered floats or exact wide integers.
pub trait Ring: Copy + Add<Output = Self> + Sub<Output = Self> + Mul<Output = Self> {
    fn lift(v: i64) -> Self;
    /// Certified sign, or None when the filter cannot decide.
    fn sgn(&self) -> Option<i8>;
}
impl Ring for FE {
    #[inline]
    fn lift(v: i64) -> FE {
        FE { v: v as f64, e: 0.0 }
    }
    #[inline]
    fn sgn(&self) -> Option<i8> {
        if self.v.abs() > self.e || self.e == 0.0 {
            Some(if self.v > 0.0 { 1 } else if self.v < 0.0 { -1 } else { 0 })
        } else {
            None
        }
    }
}
impl Ring for W {
    #[inline]
    fn lift(v: i64) -> W {
        W::from_i64(v)
    }
    #[inline]
    fn sgn(&self) -> Option<i8> {
        Some(self.sign())
    }
}

#[inline]
pub(crate) fn orient<R: Ring>(p: &[i64; 3], q: &[i64; 3], r: &[i64; 3]) -> R {
    R::lift(q[0] - p[0]) * R::lift(r[1] - p[1]) - R::lift(q[1] - p[1]) * R::lift(r[0] - p[0])
}

/// Exact sign of the 2-D orientation (see module doc: i128 is exact in the domain).
#[inline]
pub(crate) fn orient_sign(p: &[i64; 3], q: &[i64; 3], r: &[i64; 3]) -> i8 {
    let v = (q[0] - p[0]) as i128 * (r[1] - p[1]) as i128 - (q[1] - p[1]) as i128 * (r[0] - p[0]) as i128;
    (v > 0) as i8 - (v < 0) as i8
}

pub(crate) fn normal<R: Ring>(t: &Tri) -> [R; 3] {
    let a = [R::lift(t[1][0] - t[0][0]), R::lift(t[1][1] - t[0][1]), R::lift(t[1][2] - t[0][2])];
    let b = [R::lift(t[2][0] - t[0][0]), R::lift(t[2][1] - t[0][1]), R::lift(t[2][2] - t[0][2])];
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}

/// 15 height expressions f - c (Python _expr_heights), generic in the number system.
pub(crate) fn heights<R: Ring>(a: &Tri, b: &Tri, c: i64) -> [R; 15] {
    let [nau, naw, nak] = normal::<R>(a);
    let [nbu, nbw, nbk] = normal::<R>(b);
    let ea: [R; 3] = std::array::from_fn(|j| {
        R::lift(a[j][2] - b[0][2] - c) * nbk + nbu * R::lift(a[j][0] - b[0][0]) + nbw * R::lift(a[j][1] - b[0][1])
    });
    let eb: [R; 3] = std::array::from_fn(|j| {
        R::lift(a[0][2] - b[j][2] - c) * nak - nau * R::lift(b[j][0] - a[0][0]) - naw * R::lift(b[j][1] - a[0][1])
    });
    let mut out = [ea[0]; 15];
    out[..3].copy_from_slice(&ea);
    out[3..6].copy_from_slice(&eb);
    for i in 0..3 {
        for k in 0..3 {
            let p1 = orient::<R>(&b[k], &b[(k + 1) % 3], &a[i]);
            let p2 = orient::<R>(&b[k], &b[(k + 1) % 3], &a[(i + 1) % 3]);
            out[6 + 3 * i + k] = p1 * ea[(i + 1) % 3] - p2 * ea[i];
        }
    }
    out
}

pub(crate) fn pair_steep<R: Ring>(a: &Tri, b: &Tri, num: i64, den: i64) -> [R; 4] {
    let (na, nb) = (normal::<R>(a), normal::<R>(b));
    let cx = na[1] * nb[2] - na[2] * nb[1];
    let cy = na[2] * nb[0] - na[0] * nb[2];
    let cz = na[0] * nb[1] - na[1] * nb[0];
    let a2 = na[0] * na[0] + na[1] * na[1] + na[2] * na[2];
    let b2 = nb[0] * nb[0] + nb[1] * nb[1] + nb[2] * nb[2];
    let par = R::lift(num) * (a2 * b2) - R::lift(den) * (cx * cx + cy * cy + cz * cz);
    let dot = na[0] * nb[0] + na[1] * nb[1] + na[2] * nb[2];
    let (sx, sy) = (na[0] + nb[0], na[1] + nb[1]);
    let (dx, dy) = (na[0] - nb[0], na[1] - nb[1]);
    [par, dot, sx * sx - sy * sy, dx * dx - dy * dy]
}

/// Per-thread counters (stats are informational; they never influence a result).
#[derive(Default, Clone, Copy)]
pub struct Stats {
    pub pairs: u64,
    pub overlapping: u64,
    pub height_exact: u64, // pairs whose height signs needed the exact 512-bit fallback
    pub steep_exact: u64,
    // RUST-3 parity counters of the Python gate's `stats` (classify_full only)
    pub orient_unc: u64,   // pairs with any of the 18 float-filter orient signs uncertified (Python orient_fallbacks)
    pub height_unc: u64,   // (pair, c in {+T,-T}) with a VALID candidate uncertified (Python height_fallbacks)
    pub report_exact: u64, // overlapping pairs whose reported lo/hi must be recomputed exactly by the caller
}

/// Signs of (f - c) at the 15 candidates, den-corrected (Python _piece_signs). Candidates not `valid` carry 0 and are
/// never read. Float filter first; the exact fallback is taken iff a VALID candidate is uncertified.
fn piece_signs(a: &Tri, b: &Tri, ob: &[[i8; 3]; 3], valid: &[bool; 15], c: i64, st: &mut Stats) -> [i8; 15] {
    let mut s = [0i8; 15];
    let hf = heights::<FE>(a, b, c);
    let mut ok = true;
    for r in 0..15 {
        if valid[r] {
            match hf[r].sgn() {
                Some(v) => s[r] = v,
                None => {
                    ok = false;
                    break;
                }
            }
        }
    }
    if !ok {
        st.height_exact += 1;
        let he = heights::<W>(a, b, c);
        for r in 0..15 {
            s[r] = he[r].sign();
        }
    }
    for i in 0..3 {
        for k in 0..3 {
            let (p1, p2) = (ob[k][i], ob[k][(i + 1) % 3]);
            let den = if p1 != 0 { p1 } else { -p2 };
            s[6 + 3 * i + k] *= den;
        }
    }
    s
}

/// Class of a CCW pair (Python _classify, per pair): 0 none, 1 conflict, 2 up, 3 down.
pub fn classify_pair(a: &Tri, b: &Tri, t_v: i64, st: &mut Stats) -> i8 {
    st.pairs += 1;
    let mut oa = [[0i8; 3]; 3];
    let mut ob = [[0i8; 3]; 3];
    for i in 0..3 {
        for j in 0..3 {
            oa[i][j] = orient_sign(&a[i], &a[(i + 1) % 3], &b[j]);
            ob[i][j] = orient_sign(&b[i], &b[(i + 1) % 3], &a[j]);
        }
    }
    for i in 0..3 {
        if oa[i].iter().all(|&x| x <= 0) || ob[i].iter().all(|&x| x <= 0) {
            return 0;
        }
    }
    st.overlapping += 1;
    let mut valid = [false; 15];
    for j in 0..3 {
        valid[j] = (0..3).all(|k| ob[k][j] >= 0);
        valid[3 + j] = (0..3).all(|k| oa[k][j] >= 0);
    }
    for i in 0..3 {
        for k in 0..3 {
            let (p1, p2) = (ob[k][i] as i16, ob[k][(i + 1) % 3] as i16);
            let (q1, q2) = (oa[i][k] as i16, oa[i][(k + 1) % 3] as i16);
            valid[6 + 3 * i + k] = p1 * p2 <= 0 && q1 * q2 <= 0 && !(p1 == 0 && p2 == 0);
        }
    }
    let s_hi = piece_signs(a, b, &ob, &valid, t_v, st);
    if !(0..15).any(|r| valid[r] && s_hi[r] <= 0) {
        return 2;
    }
    let s_lo = piece_signs(a, b, &ob, &valid, -t_v, st);
    if !(0..15).any(|r| valid[r] && s_lo[r] >= 0) {
        3
    } else {
        1
    }
}

/// Steep-pair route (Python: g = _filtered(_expr_pair_steep), par = g0>=0 & dot!=0, axis_x = dot>0 ? g2>=0 : g3>=0).
/// Returns [par 0/1, dot sign, axis_x 0/1].
pub fn steep_route(a: &Tri, b: &Tri, num: i64, den: i64, st: &mut Stats) -> [i8; 3] {
    st.pairs += 1;
    let gf = pair_steep::<FE>(a, b, num, den);
    let signs: [i8; 4] = match (gf[0].sgn(), gf[1].sgn(), gf[2].sgn(), gf[3].sgn()) {
        (Some(p), Some(d), Some(x), Some(y)) => [p, d, x, y],
        _ => {
            st.steep_exact += 1;
            pr::expr_pair_steep(a, b, num, den).map(|w| w.sign())
        }
    };
    let dot = signs[1];
    let par = signs[0] >= 0 && dot != 0;
    let axis_x = if dot > 0 { signs[2] >= 0 } else { signs[3] >= 0 };
    [par as i8, dot, axis_x as i8]
}

fn tri(v: &[i64], i: usize) -> Tri {
    pr::tri_at(v, i)
}

/// Chunk length for `n` items on `nthreads` threads (contiguous chunks, same partition as RUST-2: ceil(n / t)).
pub(crate) fn chunk_len(n: usize, nthreads: usize) -> usize {
    let t = nthreads.clamp(1, 16).min(n.max(1));
    ((n + t - 1) / t).max(1)
}

/// Run `f(job, &mut Stats)` for every job on its own scoped thread (one job: on the caller's thread) and merge the
/// per-thread stats. Jobs own disjoint `&mut` output chunks (split with `chunks_mut`), so no `unsafe` is needed.
fn run_jobs<J: Send, F>(jobs: Vec<J>, out_stats: &mut Stats, f: F)
where
    F: Fn(J, &mut Stats) + Sync,
{
    if jobs.len() <= 1 {
        for j in jobs {
            f(j, out_stats);
        }
        return;
    }
    let mut all = vec![Stats::default(); jobs.len()];
    std::thread::scope(|sc| {
        for (j, s) in jobs.into_iter().zip(all.iter_mut()) {
            let f = &f;
            sc.spawn(move || f(j, s));
        }
    });
    for s in all {
        out_stats.pairs += s.pairs;
        out_stats.overlapping += s.overlapping;
        out_stats.height_exact += s.height_exact;
        out_stats.steep_exact += s.steep_exact;
        out_stats.orient_unc += s.orient_unc;
        out_stats.height_unc += s.height_unc;
        out_stats.report_exact += s.report_exact;
    }
}

/// Classify pairs of CCW triangles given as two (n,3,3) arrays.
pub fn classify_arrays(a: &[i64], b: &[i64], n: usize, t_v: i64, nthreads: usize, out: &mut [i8]) -> Result<Stats, Status> {
    if a.len() != 9 * n || b.len() != 9 * n || out.len() != n {
        return Err(Status::BadShape);
    }
    pr::check_tris(a)?;
    pr::check_tris(b)?;
    if !(t_v > -pr::C_LIMIT && t_v < pr::C_LIMIT) {
        return Err(Status::BadArgument);
    }
    let mut st = Stats::default();
    let per = chunk_len(n, nthreads);
    let jobs: Vec<(usize, &mut [i8])> = out.chunks_mut(per).enumerate().map(|(k, o)| (k * per, o)).collect();
    run_jobs(jobs, &mut st, |(lo, o), s| {
        for (k, slot) in o.iter_mut().enumerate() {
            *slot = classify_pair(&tri(a, lo + k), &tri(b, lo + k), t_v, s);
        }
    });
    Ok(st)
}

/// Classify index pairs into ONE triangle array (no gather): `tris` (m,3,3) CCW, `pairs` (n,2) int64 indices.
pub fn classify_indexed(tris: &[i64], pairs: &[i64], t_v: i64, nthreads: usize, out: &mut [i8]) -> Result<Stats, Status> {
    let n = out.len();
    if tris.len() % 9 != 0 || pairs.len() != 2 * n {
        return Err(Status::BadShape);
    }
    let m = (tris.len() / 9) as i64;
    pr::check_tris(tris)?;
    if !(t_v > -pr::C_LIMIT && t_v < pr::C_LIMIT) || !pairs.iter().all(|&i| 0 <= i && i < m) {
        return Err(Status::BadArgument);
    }
    let mut st = Stats::default();
    let per = chunk_len(n, nthreads);
    let jobs: Vec<(usize, &mut [i8])> = out.chunks_mut(per).enumerate().map(|(k, o)| (k * per, o)).collect();
    run_jobs(jobs, &mut st, |(lo, o), s| {
        for (k, slot) in o.iter_mut().enumerate() {
            let p = lo + k;
            *slot = classify_pair(&tri(tris, pairs[2 * p] as usize), &tri(tris, pairs[2 * p + 1] as usize), t_v, s);
        }
    });
    Ok(st)
}

/// Steep route for two (n,3,3) arrays; out is (n,3) int8.
pub fn steep_arrays(a: &[i64], b: &[i64], n: usize, num: i64, den: i64, nthreads: usize, out: &mut [i8]) -> Result<Stats, Status> {
    if a.len() != 9 * n || b.len() != 9 * n || out.len() != 3 * n {
        return Err(Status::BadShape);
    }
    pr::check_tris(a)?;
    pr::check_tris(b)?;
    if !(0 < num && num < den && den <= pr::RATIO_LIMIT) {
        return Err(Status::BadArgument);
    }
    let mut st = Stats::default();
    let per = chunk_len(n, nthreads);
    let jobs: Vec<(usize, &mut [i8])> = out.chunks_mut(3 * per).enumerate().map(|(k, o)| (k * per, o)).collect();
    run_jobs(jobs, &mut st, |(lo, o), s| {
        for k in 0..o.len() / 3 {
            let r = steep_route(&tri(a, lo + k), &tri(b, lo + k), num, den, s);
            o[3 * k..3 * k + 3].copy_from_slice(&r);
        }
    });
    Ok(st)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn lcg(s: &mut u64) -> i64 {
        *s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (*s >> 33) as i64
    }

    fn rand_tri(s: &mut u64, span: i64, off: i64) -> Tri {
        let o = [lcg(s) % off, lcg(s) % off, lcg(s) % off];
        let mut t = [[0i64; 3]; 3];
        for p in t.iter_mut() {
            for c in 0..3 {
                p[c] = (o[c] + lcg(s) % span).clamp(-(1 << 45) + 1, (1 << 45) - 1);
            }
        }
        t
    }

    #[test]
    fn filtered_classify_equals_exact_classify() {
        let mut s = 7u64;
        let mut st = Stats::default();
        let mut classes = [0usize; 4];
        for k in 0..20000 {
            let span = [1 << 8, 1 << 20, 1 << 30][k % 3];
            let a = rand_tri(&mut s, span, 1 << 30);
            let mut b = if k % 4 == 0 { a } else { rand_tri(&mut s, span, 1 << 30) };
            if k % 4 == 1 {
                b = [[a[0][0], a[0][1], a[0][2] + 50], a[1], a[2]];
            }
            let (a, oka) = pr::ccw(&a);
            let (b, okb) = pr::ccw(&b);
            if !(oka && okb) {
                continue;
            }
            for t_v in [0i64, 1, 1 << 20] {
                let got = classify_pair(&a, &b, t_v, &mut st);
                assert_eq!(got, pr::classify(&a, &b, t_v));
                classes[got as usize] += 1;
            }
        }
        assert!(classes.iter().all(|&c| c > 0), "all classes exercised: {:?}", classes);
    }

    #[test]
    fn steep_route_equals_exact() {
        let mut s = 11u64;
        let mut st = Stats::default();
        for k in 0..5000 {
            let a = rand_tri(&mut s, 1 << (10 + k % 20), 1 << 20);
            let b = if k % 3 == 0 { a } else { rand_tri(&mut s, 1 << (10 + k % 20), 1 << 20) };
            let g = pr::expr_pair_steep(&a, &b, 1, 1024).map(|w| w.sign());
            let dot = g[1];
            let want = [(g[0] >= 0 && dot != 0) as i8, dot, (if dot > 0 { g[2] >= 0 } else { g[3] >= 0 }) as i8];
            assert_eq!(steep_route(&a, &b, 1, 1024, &mut st), want);
        }
    }

    #[test]
    fn thread_count_does_not_change_output() {
        let mut s = 3u64;
        let n = 3001;
        let mut a = Vec::new();
        let mut b = Vec::new();
        for _ in 0..n {
            for t in [rand_tri(&mut s, 1 << 12, 1 << 12), rand_tri(&mut s, 1 << 12, 1 << 12)].iter().enumerate() {
                let (c, _) = pr::ccw(t.1);
                let dst = if t.0 == 0 { &mut a } else { &mut b };
                for p in c.iter() {
                    dst.extend_from_slice(p);
                }
            }
        }
        let mut o1 = vec![0i8; n];
        let mut o3 = vec![0i8; n];
        classify_arrays(&a, &b, n, 5, 1, &mut o1).unwrap();
        classify_arrays(&a, &b, n, 5, 3, &mut o3).unwrap();
        assert_eq!(o1, o3);
    }
}


// ---- RUST-3: classification + reported lo/hi + Python-stats parity in ONE pass -----------------------------------------
/// `_REPORT_ERR_V` of ownership_exact (reported approximations whose bound exceeds it are recomputed exactly).
const REPORT_ERR_V: f64 = 16384.0;
/// Flag bit: lo/hi of this pair were NOT produced natively (some valid candidate bound > REPORT_ERR_V); the caller
/// recomputes them with the Python exact path. All other overlapping pairs carry lo/hi bit-identical to Python.
pub const FLAG_REPORT_EXACT: u8 = 1;

/// Signs of f - c with the Python semantics (both c always evaluated by the caller): (signs, float filter uncertain on
/// a valid candidate). Exact fallback iff uncertain.
fn piece_signs_full(a: &Tri, b: &Tri, ob: &[[i8; 3]; 3], valid: &[bool; 15], c: i64) -> ([i8; 15], bool) {
    let mut s = [0i8; 15];
    let hf = heights::<FE>(a, b, c);
    let mut unc = false;
    for r in 0..15 {
        match hf[r].sgn() {
            Some(v) => s[r] = v,
            None => {
                if valid[r] {
                    unc = true;
                }
            }
        }
    }
    if unc {
        let he = heights::<W>(a, b, c);
        for r in 0..15 {
            s[r] = he[r].sign();
        }
    }
    for i in 0..3 {
        for k in 0..3 {
            let (p1, p2) = (ob[k][i], ob[k][(i + 1) % 3]);
            s[6 + 3 * i + k] *= if p1 != 0 { p1 } else { -p2 };
        }
    }
    (s, unc)
}

/// Float quotients f at the 15 candidates (Python `_approx_heights` float path), min/max over `valid`.
/// None when a valid candidate's error bound exceeds REPORT_ERR_V (or is NaN): the caller recomputes exactly.
pub(crate) fn approx_lo_hi(a: &Tri, b: &Tri, valid: &[bool; 15]) -> Option<(f64, f64)> {
    let h = heights::<FE>(a, b, 0);
    let nb2 = normal::<FE>(b)[2];
    let na2 = normal::<FE>(a)[2];
    let mut den = [nb2; 15];
    for j in 0..3 {
        den[3 + j] = na2;
    }
    for i in 0..3 {
        for k in 0..3 {
            let p1 = orient::<FE>(&b[k], &b[(k + 1) % 3], &a[i]);
            let p2 = orient::<FE>(&b[k], &b[(k + 1) % 3], &a[(i + 1) % 3]);
            den[6 + 3 * i + k] = (p1 - p2) * nb2;
        }
    }
    let (mut lo, mut hi) = (f64::INFINITY, f64::NEG_INFINITY);
    let mut any = false;
    for r in 0..15 {
        let (nu, de) = (h[r], den[r]);
        let ok = de.v.abs() > 2.0 * de.e;
        let q = if ok { nu.v / de.v } else { 0.0 };
        let err = if ok { (nu.e + q.abs() * de.e) / (de.v.abs() - de.e) } else { f64::INFINITY };
        if valid[r] {
            if !(err <= REPORT_ERR_V) {
                return None;
            }
            any = true;
            // np.nanmin/nanmax over valid candidates (q is never NaN here: err <= bound implies finite operands)
            if q < lo {
                lo = q;
            }
            if q > hi {
                hi = q;
            }
        }
    }
    if any { Some((lo, hi)) } else { None }
}

/// Per-pair result of the Python `_classify` row (RUST-4: shared by classify_full and the direct gate).
#[derive(Clone, Copy)]
pub(crate) struct PairOut {
    pub cls: i8,
    pub lo: f64,
    pub hi: f64,
    pub report_exact: bool, // lo/hi not produced by the float path (caller computes them exactly)
    pub orient_unc: bool,   // any of the 18 float-filter orient signs uncertified (Python orient_fallbacks row)
    pub height_unc: u8,     // (c = +T, c = -T) evaluations with a VALID candidate uncertified (height_fallbacks)
    pub valid: [bool; 15],
}

/// `_classify` for one CCW pair. `report`: also produce the float lo/hi (else lo = hi = 0, report_exact = false).
pub(crate) fn classify_pair_out(a: &Tri, b: &Tri, t_v: i64, report: bool) -> PairOut {
    let mut out = PairOut { cls: 0, lo: 0.0, hi: 0.0, report_exact: false, orient_unc: false, height_unc: 0,
                            valid: [false; 15] };
    let mut oa = [[0i8; 3]; 3];
    let mut ob = [[0i8; 3]; 3];
    let mut unc = false;
    for i in 0..3 {
        for j in 0..3 {
            oa[i][j] = orient_sign(&a[i], &a[(i + 1) % 3], &b[j]);
            ob[i][j] = orient_sign(&b[i], &b[(i + 1) % 3], &a[j]);
            unc |= orient::<FE>(&a[i], &a[(i + 1) % 3], &b[j]).sgn().is_none()
                | orient::<FE>(&b[i], &b[(i + 1) % 3], &a[j]).sgn().is_none();
        }
    }
    out.orient_unc = unc;
    for i in 0..3 {
        if oa[i].iter().all(|&x| x <= 0) || ob[i].iter().all(|&x| x <= 0) {
            return out;
        }
    }
    let valid = validity(&oa, &ob);
    out.valid = valid;
    let (s_hi, u1) = piece_signs_full(a, b, &ob, &valid, t_v);
    let (s_lo, u2) = piece_signs_full(a, b, &ob, &valid, -t_v);
    out.height_unc = u1 as u8 + u2 as u8;
    let up = !(0..15).any(|r| valid[r] && s_hi[r] <= 0);
    let down = !(0..15).any(|r| valid[r] && s_lo[r] >= 0);
    out.cls = if up { 2 } else if down { 3 } else { 1 };
    if report {
        match approx_lo_hi(a, b, &valid) {
            Some((lo, hi)) => {
                out.lo = lo;
                out.hi = hi;
            }
            None => out.report_exact = true,
        }
    }
    out
}

/// Python `_validity` for one pair from its exact orient signs.
pub(crate) fn validity(oa: &[[i8; 3]; 3], ob: &[[i8; 3]; 3]) -> [bool; 15] {
    let mut valid = [false; 15];
    for j in 0..3 {
        valid[j] = (0..3).all(|k| ob[k][j] >= 0);
        valid[3 + j] = (0..3).all(|k| oa[k][j] >= 0);
    }
    for i in 0..3 {
        for k in 0..3 {
            let (p1, p2) = (ob[k][i] as i16, ob[k][(i + 1) % 3] as i16);
            let (q1, q2) = (oa[i][k] as i16, oa[i][(k + 1) % 3] as i16);
            valid[6 + 3 * i + k] = p1 * p2 <= 0 && q1 * q2 <= 0 && !(p1 == 0 && p2 == 0);
        }
    }
    valid
}

/// Signs of f - c at the 15 candidates, den-corrected, with the Python fallback rule (`_piece_signs`):
/// (signs, uncertain on a valid candidate). Used by the clearance check of the direct gate.
pub(crate) fn piece_signs_pub(a: &Tri, b: &Tri, ob: &[[i8; 3]; 3], valid: &[bool; 15], c: i64) -> ([i8; 15], bool) {
    piece_signs_full(a, b, ob, valid, c)
}

/// Full per-pair result of the Python `_classify` (class, reported lo/hi) plus its stats contributions.
pub fn classify_full_pair(a: &Tri, b: &Tri, t_v: i64, st: &mut Stats) -> (i8, f64, f64, u8) {
    st.pairs += 1;
    let o = classify_pair_out(a, b, t_v, true);
    st.orient_unc += o.orient_unc as u64;
    if o.cls == 0 {
        return (0, 0.0, 0.0, 0);
    }
    st.overlapping += 1;
    st.height_unc += o.height_unc as u64;
    st.height_exact += o.height_unc as u64;
    if o.report_exact {
        st.report_exact += 1;
        (o.cls, 0.0, 0.0, FLAG_REPORT_EXACT)
    } else {
        (o.cls, o.lo, o.hi, 0)
    }
}

/// classify_full over two (n,3,3) CCW triangle arrays.
#[allow(clippy::too_many_arguments)]
pub fn classify_full_arrays(a: &[i64], b: &[i64], n: usize, t_v: i64, nthreads: usize, cls: &mut [i8], lo: &mut [f64],
                            hi: &mut [f64], flags: &mut [u8]) -> Result<Stats, Status> {
    if a.len() != 9 * n || b.len() != 9 * n || cls.len() != n || lo.len() != n || hi.len() != n || flags.len() != n {
        return Err(Status::BadShape);
    }
    pr::check_tris(a)?;
    pr::check_tris(b)?;
    if !(t_v > -pr::C_LIMIT && t_v < pr::C_LIMIT) {
        return Err(Status::BadArgument);
    }
    let mut st = Stats::default();
    let per = chunk_len(n, nthreads);
    type Job<'a> = (usize, &'a mut [i8], &'a mut [f64], &'a mut [f64], &'a mut [u8]);
    let jobs: Vec<Job> = cls.chunks_mut(per).zip(lo.chunks_mut(per)).zip(hi.chunks_mut(per)).zip(flags.chunks_mut(per))
        .enumerate().map(|(k, (((c, l), h), f))| (k * per, c, l, h, f)).collect();
    run_jobs(jobs, &mut st, |(s0, c, l, h, f), s| {
        for k in 0..c.len() {
            let (cc, ll, hh, ff) = classify_full_pair(&tri(a, s0 + k), &tri(b, s0 + k), t_v, s);
            c[k] = cc;
            l[k] = ll;
            h[k] = hh;
            f[k] = ff;
        }
    });
    Ok(st)
}
