//! RUST-4: DIRECT native entry point of the exact ownership gate: the whole `ownership_exact.validate` (claims -> domain
//! checks -> V transform -> degenerate / flat classes -> candidate sweeps -> F x F classification + per-owner-pair
//! aggregation -> mixed (S x S, S x F) phase -> verdicts -> declared crossings and clearance -> report), returning the
//! report as the bytes of `json.dumps(report, ensure_ascii=False, separators=(",", ":"))` (Python insertion order).
//!
//! The Python module stays the REFERENCE and the default authority (handoffs/RUST-4-design.md). This is a port of that
//! one function, written against the reference source pinned in `REFERENCE_SHA256`; the bridge refuses to run it
//! against any other reference. Parity rules that decide report bytes (each mirrors the reference exactly):
//! * float filter (FE) in numpy operation order; a batch row whose filter leaves any sign undecided is re-evaluated in
//!   exact 512-bit integers and counted in the matching `stats` key; a key exists iff the reference evaluated that
//!   batch kind at least once (even with 0 rows);
//! * `height_fallbacks` counts both c = +T and c = -T evaluations of every overlapping pair (no early out);
//! * reported extrema: FE quotients; rows whose bound is not <= 2^14 V use correctly rounded exact quotients (Python
//!   `float(Fraction(num, den))`, round-half-even);
//! * Python `min()` / `round()` semantics, stable owner sort (UTF-8 byte order == code point order), last index wins in
//!   `idx_of`, error ordering, string escaping of `ensure_ascii=False`.
//! Inputs inside the supported domain on which the reference RAISES return an error status (never a report).

use crate::gate::{self, Ring, FE};
use crate::predicates::{self as pr, Tri, W};
use crate::{coords, sweep, Status};
use std::collections::{BTreeMap, BTreeSet, HashMap};

/// ownership_exact.VALIDATOR_VERSION implemented here.
pub const VALIDATOR_VERSION: &str = "ownership-exact@2";
/// sha256 of the compiler/ownership_exact.py this port reproduces (the bridge requires equality with the imported module).
pub const REFERENCE_SHA256: &str = "sha256:d6d2b5a3e179011538e02c7ffcd8fc026d49e8f55e600f29f2b42766648788b2";

const MAX_POLICY_MM: i64 = 1_000_000;
const MAX_RATIO_DEN: i64 = 1 << 24;
const INT63: i64 = 1 << 62;
const D_LIMIT: i64 = 1 << 31;
const CHUNK: usize = 200_000;
const V_PER_METRE: i64 = 1 << 29;

pub struct ClaimIn<'a> {
    pub owner: &'a str,
    pub class: &'a str,
    pub pos: &'a [i64],  // (n,3) int64 ECEF quanta, row-major
    pub tris: &'a [i64], // (m,3) vertex indices (int64; out-of-range values are reported, never used)
}

pub struct CrossIn<'a> {
    pub over: &'a str,
    pub under: &'a str,
    pub relation: &'a str,
    pub clearance_mm: i64,
}

pub struct PolicyIn {
    pub coincide_mm: i64,
    pub theta: (i64, i64),
    pub alpha: (i64, i64),
    pub b2b_error: bool,
}

/// Informational work counters (never part of the report).
pub const N_COUNTERS: usize = 6;
#[derive(Default, Debug, Clone, Copy)]
pub struct Counters {
    pub flat_pairs: u64,        // F x F candidate pairs classified (both triangles with nonzero projected area)
    pub flat_overlapping: u64,  // ... with a positive-area overlap
    pub steep_routed: u64,      // mixed-phase candidate pairs routed by the near-parallel predicate
    pub steep_classified: u64,  // ... classified along x or y
    pub report_exact_rows: u64, // rows whose reported extrema were computed from exact quotients
    pub clearance_rows: u64,    // pieces re-evaluated for declared crossings
}

impl Counters {
    pub fn to_array(self) -> [u64; N_COUNTERS] {
        [self.flat_pairs, self.flat_overlapping, self.steep_routed, self.steep_classified, self.report_exact_rows,
         self.clearance_rows]
    }
}

// ---- report value + Python json.dumps encoding ---------------------------------------------------------------------
enum J {
    Int(i64),
    Str(String),
    Bool(bool),
    List(Vec<J>),
    Obj(Vec<(String, J)>),
}

fn s(v: &str) -> J {
    J::Str(v.to_string())
}

fn obj(items: Vec<(&str, J)>) -> J {
    J::Obj(items.into_iter().map(|(k, v)| (k.to_string(), v)).collect())
}

/// Python json encode_basestring (ensure_ascii=False): escape '"', '\\' and every char < 0x20.
fn enc_str(v: &str, out: &mut Vec<u8>) {
    out.push(b'"');
    for ch in v.chars() {
        match ch {
            '"' => out.extend_from_slice(b"\\\""),
            '\\' => out.extend_from_slice(b"\\\\"),
            '\n' => out.extend_from_slice(b"\\n"),
            '\r' => out.extend_from_slice(b"\\r"),
            '\t' => out.extend_from_slice(b"\\t"),
            '\u{8}' => out.extend_from_slice(b"\\b"),
            '\u{c}' => out.extend_from_slice(b"\\f"),
            c if (c as u32) < 0x20 => out.extend_from_slice(format!("\\u{:04x}", c as u32).as_bytes()),
            c => {
                let mut b = [0u8; 4];
                out.extend_from_slice(c.encode_utf8(&mut b).as_bytes());
            }
        }
    }
    out.push(b'"');
}

fn enc(v: &J, out: &mut Vec<u8>) {
    match v {
        J::Int(i) => out.extend_from_slice(i.to_string().as_bytes()),
        J::Str(t) => enc_str(t, out),
        J::Bool(b) => out.extend_from_slice(if *b { b"true" } else { b"false" }),
        J::List(xs) => {
            out.push(b'[');
            for (k, x) in xs.iter().enumerate() {
                if k > 0 {
                    out.push(b',');
                }
                enc(x, out);
            }
            out.push(b']');
        }
        J::Obj(kv) => {
            out.push(b'{');
            for (k, (key, x)) in kv.iter().enumerate() {
                if k > 0 {
                    out.push(b',');
                }
                enc_str(key, out);
                out.push(b':');
                enc(x, out);
            }
            out.push(b'}');
        }
    }
}

// ---- small helpers -------------------------------------------------------------------------------------------------
/// Python `v_to_mm`: int(round(float(v) * 1000 / 2**29)); the reference raises on a non-finite value.
fn v_to_mm(v: f64) -> Result<i64, Status> {
    let x = v * 1000.0 / (V_PER_METRE as f64);
    if !x.is_finite() {
        return Err(Status::BadArgument);
    }
    Ok(x.round_ties_even() as i64)
}

/// Python `min(cur, x)`: keeps `cur` unless x < cur (NaN never replaces).
#[inline]
fn pymin(cur: &mut f64, x: f64) {
    if x < *cur {
        *cur = x;
    }
}

fn sign_fe(x: &FE) -> Option<i8> {
    x.sgn()
}

/// Parallel map over 0..n in contiguous chunks (`gate::chunk_len`); the result does not depend on the thread count.
fn par_map<T: Send + Clone, F: Fn(usize) -> T + Sync>(n: usize, nthreads: usize, init: T, f: F) -> Vec<T> {
    let mut out = vec![init; n];
    if n == 0 {
        return out;
    }
    let per = gate::chunk_len(n, nthreads);
    if per >= n {
        for (k, slot) in out.iter_mut().enumerate() {
            *slot = f(k);
        }
        return out;
    }
    std::thread::scope(|sc| {
        for (c, chunk) in out.chunks_mut(per).enumerate() {
            let f = &f;
            sc.spawn(move || {
                for (j, slot) in chunk.iter_mut().enumerate() {
                    *slot = f(c * per + j);
                }
            });
        }
    });
    out
}

/// Stats with the reference's key-presence semantics.
#[derive(Default)]
struct Stats(BTreeMap<&'static str, i64>);
impl Stats {
    fn add(&mut self, k: &'static str, n: u64) {
        *self.0.entry(k).or_insert(0) += n as i64;
    }
    fn set(&mut self, k: &'static str, n: u64) {
        self.0.insert(k, n as i64);
    }
}

// ---- predicates in the FE number system with the reference's undecided-row rule -------------------------------------
fn fe_l(v: i64) -> FE {
    FE::lift(v)
}

/// (`_expr_nonzero` exact signs, row undecided by the filter)
fn nonzero_signs(t: &Tri) -> ([i8; 3], bool) {
    let n = gate::normal::<FE>(t);
    match (sign_fe(&n[0]), sign_fe(&n[1]), sign_fe(&n[2])) {
        (Some(a), Some(b), Some(c)) => ([a, b, c], false),
        _ => (pr::normal(t).map(|w| w.sign()), true),
    }
}

/// `_expr_flat` sign (>= 0: flat-ish), row undecided flag.
fn flat_sign(t: &Tri, num: i64, den: i64) -> (i8, bool) {
    let [nu, nw, nh] = gate::normal::<FE>(t);
    let x = fe_l(den) * (nh * nh) - fe_l(num) * (nu * nu + nw * nw + nh * nh);
    match sign_fe(&x) {
        Some(v) => (v, false),
        None => (pr::expr_flat(t, num, den)[0].sign(), true),
    }
}

/// `_expr_tilt_exclusion` signs, row undecided flag.
fn tilt_signs(t: &Tri, d: i64, rn: i64, p1: i64, p2: i64) -> ([i8; 2], bool) {
    let [nu, nw, nh] = gate::normal::<FE>(t);
    let n2 = nu * nu + nw * nw + nh * nh;
    let x = fe_l(d) * (nh * nh) - fe_l(rn) * n2;
    let y = x * x - fe_l(p1) * (fe_l(p2) * (n2 * n2));
    match (sign_fe(&x), sign_fe(&y)) {
        (Some(a), Some(b)) => ([a, b], false),
        _ => (pr::expr_tilt_exclusion(t, d, rn, p1, p2).map(|w| w.sign()), true),
    }
}

/// `_ccw` for one triangle: (oriented, nonzero projected area, row undecided by the filter).
fn ccw(t: &Tri) -> (Tri, bool, bool) {
    let unc = gate::orient::<FE>(&t[0], &t[1], &t[2]).sgn().is_none();
    let s = gate::orient_sign(&t[0], &t[1], &t[2]);
    if s < 0 {
        ([t[0], t[2], t[1]], true, unc)
    } else {
        (*t, s != 0, unc)
    }
}

/// `_expr_pair_steep` signs, row undecided flag.
fn steep_signs(a: &Tri, b: &Tri, num: i64, den: i64) -> ([i8; 4], bool) {
    let g = gate::pair_steep::<FE>(a, b, num, den);
    match (sign_fe(&g[0]), sign_fe(&g[1]), sign_fe(&g[2]), sign_fe(&g[3])) {
        (Some(p), Some(d), Some(x), Some(y)) => ([p, d, x, y], false),
        _ => (pr::expr_pair_steep(a, b, num, den).map(|w| w.sign()), true),
    }
}

// ---- exact reporting quotients: correctly rounded num / den (Python int true division) -------------------------------
fn bitlen(m: &[u64]) -> usize {
    for i in (0..m.len()).rev() {
        if m[i] != 0 {
            return 64 * i + 64 - m[i].leading_zeros() as usize;
        }
    }
    0
}

fn shl(m: &[u64], k: usize) -> Vec<u64> {
    let (w, b) = (k / 64, k % 64);
    let mut r = vec![0u64; m.len() + w + 1];
    for i in 0..m.len() {
        r[i + w] |= m[i] << b;
        if b > 0 {
            r[i + w + 1] |= m[i] >> (64 - b);
        }
    }
    r
}

fn bit(m: &[u64], i: usize) -> u64 {
    (m[i / 64] >> (i % 64)) & 1
}

fn ge(a: &[u64], b: &[u64]) -> bool {
    let n = a.len().max(b.len());
    for i in (0..n).rev() {
        let (x, y) = (*a.get(i).unwrap_or(&0), *b.get(i).unwrap_or(&0));
        if x != y {
            return x > y;
        }
    }
    true
}

fn sub_assign(a: &mut [u64], b: &[u64]) {
    let mut borrow = 0u64;
    for i in 0..a.len() {
        let y = *b.get(i).unwrap_or(&0);
        let (d1, c1) = a[i].overflowing_sub(y);
        let (d2, c2) = d1.overflowing_sub(borrow);
        a[i] = d2;
        borrow = (c1 || c2) as u64;
    }
    assert!(borrow == 0, "exact quotient: subtraction underflow");
}

/// 2^e as f64 for a normal exponent.
fn pow2(e: i64) -> f64 {
    assert!((-1022..=1023).contains(&e), "exact quotient: exponent out of the normal range");
    f64::from_bits(((e + 1023) as u64) << 52)
}

/// float(Fraction(num, den)) for den != 0: correctly rounded (round-half-even), +0.0 for num == 0.
pub(crate) fn div_round(num: W, den: W) -> f64 {
    let (nneg, nm) = num.sign_magnitude();
    let (dneg, dm) = den.sign_magnitude();
    let (bn, bd) = (bitlen(&nm), bitlen(&dm));
    assert!(bd > 0, "exact quotient: zero denominator");
    if bn == 0 {
        return 0.0;
    }
    let sh = bd as i64 - bn as i64 + 55; // quotient in [2^54, 2^56)
    let nn = shl(&nm, sh.max(0) as usize);
    let dd = shl(&dm, (-sh).max(0) as usize);
    let mut r = vec![0u64; nn.len().max(dd.len()) + 1];
    let mut q: u64 = 0;
    for i in (0..bitlen(&nn)).rev() {
        // r = 2 r + bit
        let mut carry = bit(&nn, i);
        for limb in r.iter_mut() {
            let nc = *limb >> 63;
            *limb = (*limb << 1) | carry;
            carry = nc;
        }
        let take = ge(&r, &dd);
        if take {
            sub_assign(&mut r, &dd);
        }
        assert!(q >> 63 == 0, "exact quotient: quotient overflow");
        q = (q << 1) | take as u64;
    }
    let sticky = r.iter().any(|&x| x != 0);
    let k = 64 - q.leading_zeros() as i64;
    assert!((55..=56).contains(&k), "exact quotient: normalisation");
    let drop = k - 53;
    let mut m = q >> drop;
    let rem = q & ((1u64 << drop) - 1);
    let half = 1u64 << (drop - 1);
    if rem > half || (rem == half && (sticky || m & 1 == 1)) {
        m += 1;
    }
    let v = (m as f64) * pow2(drop - sh);
    if nneg != dneg {
        -v
    } else {
        v
    }
}

/// Exact `_approx_heights` row: the 15 correctly rounded quotients; (nanmin, nanmax) over `valid`, NaN if none valid.
pub(crate) fn exact_lo_hi(a: &Tri, b: &Tri, valid: &[bool; 15]) -> (f64, f64) {
    let h = pr::expr_heights(a, b, 0);
    let nb = pr::normal(b)[2];
    let na = pr::normal(a)[2];
    let (mut lo, mut hi, mut any) = (f64::INFINITY, f64::NEG_INFINITY, false);
    for r in 0..15 {
        if !valid[r] {
            continue;
        }
        let den = if r < 3 {
            nb
        } else if r < 6 {
            na
        } else {
            let (i, k) = ((r - 6) / 3, (r - 6) % 3);
            let p1 = pr::orient(&b[k], &b[(k + 1) % 3], &a[i]);
            let p2 = pr::orient(&b[k], &b[(k + 1) % 3], &a[(i + 1) % 3]);
            (p1 - p2) * nb
        };
        let q = if den.sign() == 0 { 0.0 } else { div_round(h[r], den) };
        any = true;
        if q < lo {
            lo = q;
        }
        if q > hi {
            hi = q;
        }
    }
    if any { (lo, hi) } else { (f64::NAN, f64::NAN) }
}

/// Reported (lo, hi) of an overlapping pair as the reference reports it (float path, else exact path).
fn report_lo_hi(a: &Tri, b: &Tri, o: &gate::PairOut, cnt: &mut Counters) -> (f64, f64) {
    if o.report_exact {
        cnt.report_exact_rows += 1;
        exact_lo_hi(a, b, &o.valid)
    } else {
        (o.lo, o.hi)
    }
}

fn tri_from(v: &[[i64; 3]], t: &[i64]) -> Tri {
    [v[t[0] as usize], v[t[1] as usize], v[t[2] as usize]]
}

fn permute(t: &Tri, p: [usize; 3]) -> Tri {
    t.map(|v| [v[p[0]], v[p[1]], v[p[2]]])
}

#[derive(Clone, Copy)]
struct Rec {
    c: i64,
    u: i64,
    d: i64,
    up_sep: f64,
    down_sep: f64,
    abs: f64,
}

#[derive(Clone, Copy, Default)]
struct SteepOut {
    unc: bool,      // pair-steep row undecided (steep_fallbacks)
    par: bool,      // near-parallel and dot != 0
    ccw_unc: u8,    // `_ccw` rows undecided for A and B (steep_fallbacks)
    classified: bool,
    orient_unc: bool,
    height_unc: u8,
    cls: i8,
    dot: i8,
}

// ---- the gate --------------------------------------------------------------------------------------------------------
/// The whole gate. Errors: OutOfExtent = frame origin outside |o| < 2^62 (reference: ValueError); OutOfDomain = frame
/// matrix outside the supported |M| <= 2^12; BadArgument = invalid policy / an input on which the reference raises.
pub fn validate(origin: [i64; 3], basis: &[f64; 9], pol: &PolicyIn, claims_in: &[ClaimIn], xs: &[CrossIn],
                nthreads: usize, cnt: &mut Counters) -> Result<Vec<u8>, Status> {
    let (nf, df) = pol.theta;
    let (na, da) = pol.alpha;
    if !(0..=MAX_POLICY_MM).contains(&pol.coincide_mm)
        || !(0 < nf && nf < df && df <= MAX_RATIO_DEN && 0 < na && na < da && da <= MAX_RATIO_DEN)
    {
        return Err(Status::BadArgument);
    }
    for c in claims_in {
        if c.pos.len() % 3 != 0 || c.tris.len() % 3 != 0 {
            return Err(Status::BadShape);
        }
    }
    let mut order: Vec<usize> = (0..claims_in.len()).collect();
    order.sort_by(|&i, &j| claims_in[i].owner.as_bytes().cmp(claims_in[j].owner.as_bytes())); // stable
    let claims: Vec<&ClaimIn> = order.iter().map(|&i| &claims_in[i]).collect();
    if !origin.iter().all(|&o| -INT63 < o && o < INT63) {
        return Err(Status::OutOfExtent);
    }
    let m = coords::frame_matrix(basis)?;
    if !m.iter().all(|&x| (-4096..=4096).contains(&x)) {
        return Err(Status::OutOfDomain);
    }
    let t_v = coords::mm_to_v(pol.coincide_mm);
    let mut stats = Stats::default();
    let mut errors: Vec<J> = Vec::new();

    let owners: Vec<&str> = claims.iter().map(|c| c.owner).collect();
    let mut seen: BTreeMap<&str, usize> = BTreeMap::new();
    for o in &owners {
        *seen.entry(o).or_insert(0) += 1;
    }
    let dups: Vec<J> = seen.iter().filter(|(_, &n)| n > 1).map(|(o, _)| s(o)).collect();
    if !dups.is_empty() {
        errors.push(obj(vec![("code", s("DUPLICATE_CLAIM_RECORD")), ("owners", J::List(dups))]));
    }

    // ---- claims: domain checks, V transform, exact degeneracy -------------------------------------------------------
    let mut valid_claims: Vec<&ClaimIn> = Vec::new();
    let mut t_all: Vec<Tri> = Vec::new();
    let mut owner: Vec<i64> = Vec::new();
    for c in &claims {
        let npos = c.pos.len() / 3;
        let ntri = c.tris.len() / 3;
        let mut problem: Option<String> = None;
        let mut tris_v: Vec<Tri> = Vec::new();
        if ntri == 0 {
            problem = Some("empty claim (no triangles)".into());
        } else if !c.tris.iter().all(|&t| t >= 0 && (t as u64) < npos as u64) {
            problem = Some("triangle index out of range".into());
        } else if npos > 0 && !c.pos.iter().all(|&p| -INT63 < p && p < INT63) {
            problem = Some("position outside the validated domain |p| < 2^62 q (checked before int64 subtraction)".into());
        } else if npos > 0 && !c.pos.chunks(3).all(|p| (0..3).all(|k| {
            let d = p[k] - origin[k];
            -D_LIMIT < d && d < D_LIMIT
        })) {
            problem = Some("position outside the validated domain |p - o| < 2^31 q".into());
        } else {
            let v: Vec<[i64; 3]> = c.pos.chunks(3).map(|p| {
                let d = [p[0] - origin[0], p[1] - origin[1], p[2] - origin[2]];
                std::array::from_fn(|r| d[0] * m[3 * r] + d[1] * m[3 * r + 1] + d[2] * m[3 * r + 2])
            }).collect();
            tris_v = c.tris.chunks(3).map(|t| tri_from(&v, t)).collect();
            let mut unc = 0u64;
            let mut bad = 0u64;
            for t in &tris_v {
                let (sg, u) = nonzero_signs(t);
                unc += u as u64;
                bad += (sg == [0, 0, 0]) as u64;
            }
            stats.add("degenerate_fallbacks", unc);
            if bad > 0 {
                problem = Some(format!("{bad} exactly degenerate triangle(s) (zero normal in the shipped quanta)"));
            }
        }
        if let Some(p) = problem {
            errors.push(obj(vec![("code", s("INVALID_CLAIM")), ("owner", s(c.owner)), ("class", s(c.class)),
                                 ("problems", J::List(vec![J::Str(p)]))]));
            continue;
        }
        valid_claims.push(c);
        let k = (valid_claims.len() - 1) as i64;
        owner.extend(std::iter::repeat(k).take(tris_v.len()));
        t_all.extend(tris_v);
    }
    let cls_of: Vec<&str> = valid_claims.iter().map(|c| c.class).collect();
    let name_of: Vec<&str> = valid_claims.iter().map(|c| c.owner).collect();
    let flat: Vec<bool> = if t_all.is_empty() {
        Vec::new()
    } else {
        let r = par_map(t_all.len(), nthreads, (0i8, false), |i| flat_sign(&t_all[i], nf, df));
        stats.add("class_fallbacks", r.iter().filter(|x| x.1).count() as u64);
        r.iter().map(|x| x.0 >= 0).collect()
    };
    stats.set("triangles", t_all.len() as u64);
    stats.set("steep_triangles", flat.iter().filter(|&&f| !f).count() as u64);

    // ---- F x F: projection along up ---------------------------------------------------------------------------------
    let fi: Vec<usize> = (0..t_all.len()).filter(|&i| flat[i]).collect();
    let mut lo2 = Vec::with_capacity(2 * fi.len());
    let mut hi2 = Vec::with_capacity(2 * fi.len());
    for &i in &fi {
        let t = &t_all[i];
        for k in 0..2 {
            lo2.push(t[0][k].min(t[1][k]).min(t[2][k]) as f64);
            hi2.push(t[0][k].max(t[1][k]).max(t[2][k]) as f64);
        }
    }
    let own_f: Vec<i64> = fi.iter().map(|&i| owner[i]).collect();
    let pairs = sweep::box_pairs(&lo2, &hi2, 2, &own_f)?;
    drop((lo2, hi2));
    stats.set("flat_candidates", pairs.len() as u64);
    let want: BTreeSet<(&str, &str)> = xs.iter().map(|x| {
        if x.over.as_bytes() <= x.under.as_bytes() { (x.over, x.under) } else { (x.under, x.over) }
    }).collect();
    let mut tfc: Vec<Tri> = Vec::with_capacity(fi.len());
    let mut ok_f: Vec<bool> = Vec::with_capacity(fi.len());
    if !fi.is_empty() {
        let r = par_map(fi.len(), nthreads, ([[0i64; 3]; 3], false, false), |k| ccw(&t_all[fi[k]]));
        stats.add("class_fallbacks", r.iter().filter(|x| x.2).count() as u64);
        for (t, ok, _) in r {
            tfc.push(t);
            ok_f.push(ok);
        }
    }
    let mut pieces: BTreeMap<(usize, usize), Rec> = BTreeMap::new();
    let mut rel_pieces: HashMap<(usize, usize), Vec<(Tri, Tri)>> = HashMap::new();
    if !pairs.is_empty() {
        stats.add("orient_fallbacks", 0);
    }
    for chunk in pairs.chunks(CHUNK) {
        let pr_ok: Vec<[i64; 2]> = chunk.iter().copied().filter(|p| ok_f[p[0] as usize] && ok_f[p[1] as usize]).collect();
        cnt.flat_pairs += pr_ok.len() as u64;
        let res = par_map(pr_ok.len(), nthreads, None, |k| {
            let p = pr_ok[k];
            Some(gate::classify_pair_out(&tfc[p[0] as usize], &tfc[p[1] as usize], t_v, true))
        });
        for (p, o) in pr_ok.iter().zip(res) {
            let o = o.expect("classified");
            stats.add("orient_fallbacks", o.orient_unc as u64);
            if o.cls == 0 {
                continue;
            }
            cnt.flat_overlapping += 1;
            stats.add("height_fallbacks", o.height_unc as u64);
            let (a, b) = (&tfc[p[0] as usize], &tfc[p[1] as usize]);
            let (lo, hi) = report_lo_hi(a, b, &o, cnt);
            let ia = owner[fi[p[0] as usize]] as usize;
            let ib = owner[fi[p[1] as usize]] as usize;
            let rec = pieces.entry((ia, ib)).or_insert(Rec { c: 0, u: 0, d: 0, up_sep: f64::INFINITY,
                                                              down_sep: f64::INFINITY, abs: f64::INFINITY });
            match o.cls {
                1 => rec.c += 1,
                2 => rec.u += 1,
                _ => rec.d += 1,
            }
            if o.cls == 2 {
                pymin(&mut rec.up_sep, lo);
            } else if o.cls == 3 {
                pymin(&mut rec.down_sep, -hi);
            } else {
                let x = if lo <= 0.0 && 0.0 <= hi {
                    0.0
                } else {
                    let (al, ah) = (lo.abs(), hi.abs());
                    if ah < al { ah } else { al }
                };
                pymin(&mut rec.abs, x);
            }
            if want.contains(&(name_of[ia], name_of[ib])) {
                rel_pieces.entry((ia, ib)).or_default().push((*a, *b));
            }
        }
    }
    stats.set("flat_pieces", pieces.values().map(|r| (r.c + r.u + r.d) as u64).sum());

    // ---- S x S and S x F ------------------------------------------------------------------------------------------
    let near: Vec<bool> = if nf * da >= (da - na) * df || t_all.is_empty() {
        vec![true; t_all.len()]
    } else {
        let (d, rn) = (df * da, nf * (da - na) + (df - nf) * na);
        let (p1, p2) = (nf * (df - nf), 4 * na * (da - na));
        let r = par_map(fi.len(), nthreads, ([0i8; 2], false), |k| tilt_signs(&t_all[fi[k]], d, rn, p1, p2));
        stats.add("tilt_fallbacks", r.iter().filter(|x| x.1).count() as u64);
        let mut keep = vec![true; t_all.len()];
        for (k, (sg, _)) in r.iter().enumerate() {
            if sg[0] > 0 && sg[1] > 0 {
                keep[fi[k]] = false;
            }
        }
        keep
    };
    stats.set("mixed_phase_triangles", near.iter().filter(|&&x| x).count() as u64);
    let si: Vec<usize> = (0..t_all.len()).filter(|&i| near[i]).collect();
    let mut lo3 = Vec::with_capacity(3 * si.len());
    let mut hi3 = Vec::with_capacity(3 * si.len());
    for &i in &si {
        let t = &t_all[i];
        for k in 0..3 {
            lo3.push(t[0][k].min(t[1][k]).min(t[2][k]) as f64 - t_v as f64);
            hi3.push(t[0][k].max(t[1][k]).max(t[2][k]) as f64 + t_v as f64);
        }
    }
    let own_s: Vec<i64> = si.iter().map(|&i| owner[i]).collect();
    let sp: Vec<[i64; 2]> = sweep::box_pairs(&lo3, &hi3, 3, &own_s)?
        .into_iter().filter(|p| !(flat[si[p[0] as usize]] && flat[si[p[1] as usize]])).collect();
    drop((lo3, hi3));
    stats.set("steep_candidates", sp.len() as u64);
    let mut steep_conf: BTreeMap<(usize, usize), i64> = BTreeMap::new();
    let mut b2b: BTreeMap<(usize, usize), i64> = BTreeMap::new();
    if !sp.is_empty() {
        stats.add("steep_fallbacks", 0);
    }
    for chunk in sp.chunks(CHUNK) {
        cnt.steep_routed += chunk.len() as u64;
        let res = par_map(chunk.len(), nthreads, SteepOut::default(), |k| {
            let (a0, b0) = (&t_all[si[chunk[k][0] as usize]], &t_all[si[chunk[k][1] as usize]]);
            let (g, unc) = steep_signs(a0, b0, na, da);
            let dot = g[1];
            let mut o = SteepOut { unc, dot, ..Default::default() };
            o.par = g[0] >= 0 && dot != 0;
            if !o.par {
                return o;
            }
            let axis_x = if dot > 0 { g[2] >= 0 } else { g[3] >= 0 };
            let perm = if axis_x { [1, 2, 0] } else { [2, 0, 1] };
            let (a, oka, ua) = ccw(&permute(a0, perm));
            let (b, okb, ub) = ccw(&permute(b0, perm));
            o.ccw_unc = ua as u8 + ub as u8;
            if !(oka && okb) {
                return o;
            }
            let po = gate::classify_pair_out(&a, &b, t_v, false);
            o.classified = true;
            o.orient_unc = po.orient_unc;
            o.height_unc = po.height_unc;
            o.cls = po.cls;
            o
        });
        for (p, o) in chunk.iter().zip(res) {
            stats.add("steep_fallbacks", o.unc as u64 + o.ccw_unc as u64);
            if o.par {
                stats.add("orient_fallbacks", 0); // `_classify` runs for every non-empty axis batch
            }
            if !o.classified {
                continue;
            }
            cnt.steep_classified += 1;
            stats.add("orient_fallbacks", o.orient_unc as u64);
            if o.cls != 0 {
                stats.add("height_fallbacks", o.height_unc as u64);
            }
            if o.cls != 1 {
                continue;
            }
            let ia = owner[si[p[0] as usize]] as usize;
            let ib = owner[si[p[1] as usize]] as usize;
            *(if o.dot > 0 { &mut steep_conf } else { &mut b2b }).entry((ia, ib)).or_insert(0) += 1;
        }
    }

    // ---- verdicts ---------------------------------------------------------------------------------------------------
    for (&(ia, ib), &n) in &steep_conf {
        errors.push(obj(vec![("code", s("DOUBLE_OWNERSHIP")), ("owners", J::List(vec![s(name_of[ia]), s(name_of[ib])])),
                             ("classes", J::List(vec![s(cls_of[ia]), s(cls_of[ib])])), ("geometry", s("steep")),
                             ("pieces", J::Int(n))]));
    }
    if pol.b2b_error {
        for (&(ia, ib), &n) in &b2b {
            errors.push(obj(vec![("code", s("BACK_TO_BACK_CONTACT")),
                                 ("owners", J::List(vec![s(name_of[ia]), s(name_of[ib])])),
                                 ("classes", J::List(vec![s(cls_of[ia]), s(cls_of[ib])])), ("pieces", J::Int(n))]));
        }
    }
    struct St<'a> {
        upper: &'a str,
        lower: &'a str,
        classes: [&'a str; 2],
        pieces: i64,
        sep_mm: i64,
    }
    let mut stacked: Vec<St> = Vec::new();
    let mut verdict: HashMap<(&str, &str), &'static str> = HashMap::new();
    for (&(ia, ib), r) in &pieces {
        let (a, b) = (name_of[ia], name_of[ib]);
        if r.c > 0 {
            verdict.insert((a, b), "conflict");
            errors.push(obj(vec![("code", s("DOUBLE_OWNERSHIP")), ("owners", J::List(vec![s(a), s(b)])),
                                 ("classes", J::List(vec![s(cls_of[ia]), s(cls_of[ib])])), ("geometry", s("flat")),
                                 ("pieces", J::Int(r.c)), ("min_abs_dz_mm_approx", J::Int(v_to_mm(r.abs)?))]));
        } else if r.u > 0 && r.d > 0 {
            verdict.insert((a, b), "mixed");
            errors.push(obj(vec![("code", s("INCONSISTENT_STACK_ORDER")), ("owners", J::List(vec![s(a), s(b)])),
                                 ("classes", J::List(vec![s(cls_of[ia]), s(cls_of[ib])])), ("up_pieces", J::Int(r.u)),
                                 ("down_pieces", J::Int(r.d))]));
        } else {
            let up = r.u > 0;
            verdict.insert((a, b), if up { "up" } else { "down" });
            let (upper, lower) = if up { (ia, ib) } else { (ib, ia) };
            stacked.push(St { upper: name_of[upper], lower: name_of[lower], classes: [cls_of[upper], cls_of[lower]],
                              pieces: r.u + r.d, sep_mm: v_to_mm(if up { r.up_sep } else { r.down_sep })? });
        }
    }
    let mut idx_of: HashMap<&str, usize> = HashMap::new();
    for (i, nm) in name_of.iter().enumerate() {
        idx_of.insert(nm, i); // last index wins (dict comprehension)
    }
    let mut declared: BTreeSet<(&str, &str)> = BTreeSet::new();
    let bad_x = |x: &CrossIn| !(0..=MAX_POLICY_MM).contains(&x.clearance_mm);
    let mut bx: Vec<&CrossIn> = xs.iter().filter(|x| bad_x(x)).collect();
    bx.sort_by(|a, b| a.relation.as_bytes().cmp(b.relation.as_bytes()));
    for x in bx {
        errors.push(obj(vec![("code", s("INVALID_CROSSING")), ("relation", s(x.relation)),
                             ("problem", J::Str(format!("min_clearance_mm must be an int in [0, {MAX_POLICY_MM}]")))]));
    }
    let mut gx: Vec<&CrossIn> = xs.iter().filter(|x| !bad_x(x)).collect();
    gx.sort_by(|a, b| a.relation.as_bytes().cmp(b.relation.as_bytes()));
    for x in gx {
        let key = if x.over.as_bytes() <= x.under.as_bytes() { (x.over, x.under) } else { (x.under, x.over) };
        declared.insert(key);
        let v = match verdict.get(&key) {
            None => {
                errors.push(obj(vec![("code", s("CROSSING_WITHOUT_OVERLAP")), ("relation", s(x.relation))]));
                continue;
            }
            Some(v) => *v,
        };
        let over_is_a = key.0 == x.over;
        if v == "conflict" || v == "mixed" || (v == "up") != over_is_a {
            errors.push(obj(vec![("code", s("COLLAPSED_STACKED_CROSSING")), ("relation", s(x.relation)),
                                 ("over", s(x.over)), ("under", s(x.under)), ("verdict", s(v))]));
            continue;
        }
        let (ia, ib) = (idx_of[key.0], idx_of[key.1]);
        let ab = rel_pieces.get(&(ia, ib)).ok_or(Status::BadArgument)?; // reference: KeyError
        let cv = coords::mm_to_v(x.clearance_mm);
        cnt.clearance_rows += ab.len() as u64;
        let mut n_bad = 0i64;
        let mut rows: Vec<(Tri, Tri, [bool; 15])> = Vec::with_capacity(ab.len());
        let (mut o_unc, mut h_unc) = (0u64, 0u64);
        for (a0, b0) in ab {
            let (a, b) = if over_is_a { (a0, b0) } else { (b0, a0) };
            let mut oa = [[0i8; 3]; 3];
            let mut ob = [[0i8; 3]; 3];
            let mut unc = false;
            for i in 0..3 {
                for j in 0..3 {
                    oa[i][j] = gate::orient_sign(&a[i], &a[(i + 1) % 3], &b[j]);
                    ob[i][j] = gate::orient_sign(&b[i], &b[(i + 1) % 3], &a[j]);
                    unc |= gate::orient::<FE>(&a[i], &a[(i + 1) % 3], &b[j]).sgn().is_none()
                        | gate::orient::<FE>(&b[i], &b[(i + 1) % 3], &a[j]).sgn().is_none();
                }
            }
            o_unc += unc as u64;
            let valid = gate::validity(&oa, &ob);
            let (sg, hu) = gate::piece_signs_pub(a, b, &ob, &valid, cv);
            h_unc += hu as u64;
            if (0..15).any(|r| valid[r] && sg[r] < 0) {
                n_bad += 1;
            }
            rows.push((*a, *b, valid));
        }
        stats.add("orient_fallbacks", o_unc);
        stats.add("height_fallbacks", h_unc);
        if n_bad > 0 {
            let mut fmin = f64::NAN; // np.nanmin over every valid candidate of every piece
            for (a, b, valid) in &rows {
                let lo = match gate::approx_lo_hi(a, b, valid) {
                    Some((lo, _)) => lo,
                    None => {
                        if valid.iter().any(|&v| v) {
                            cnt.report_exact_rows += 1;
                        }
                        exact_lo_hi(a, b, valid).0
                    }
                };
                if !lo.is_nan() && (fmin.is_nan() || lo < fmin) {
                    fmin = lo;
                }
            }
            errors.push(obj(vec![("code", s("CLEARANCE_VIOLATION")), ("relation", s(x.relation)), ("over", s(x.over)),
                                 ("under", s(x.under)), ("pieces_below_clearance", J::Int(n_bad)),
                                 ("required_mm", J::Int(x.clearance_mm)),
                                 ("min_separation_mm_approx", J::Int(v_to_mm(fmin)?))]));
        }
    }
    let stacked_j: Vec<J> = stacked.iter().map(|st| {
        let key = if st.upper.as_bytes() <= st.lower.as_bytes() { (st.upper, st.lower) } else { (st.lower, st.upper) };
        let dec = declared.contains(&key);
        obj(vec![("upper", s(st.upper)), ("lower", s(st.lower)),
                 ("classes", J::List(vec![s(st.classes[0]), s(st.classes[1])])), ("pieces", J::Int(st.pieces)),
                 ("min_separation_mm_approx", J::Int(st.sep_mm)), ("declared_crossing", J::Bool(dec)),
                 ("order", s(if dec { "DECLARED_CERTIFIED" } else { "OBSERVED_NOT_CERTIFIED" }))])
    }).collect();
    stats.set("back_to_back_pairs", b2b.len() as u64);
    stats.set("back_to_back_pieces", b2b.values().sum::<i64>() as u64);

    let status = if errors.is_empty() { "OK" } else { "ERROR" };
    let owners_sorted: BTreeSet<&str> = owners.iter().copied().collect();
    let report = obj(vec![
        ("schema", s("o3e.ownership_report")),
        ("schema_version", J::Int(2)),
        ("validator", s(VALIDATOR_VERSION)),
        ("policy", obj(vec![("coincide_mm", J::Int(pol.coincide_mm)), ("coincide_v", J::Int(t_v)),
                            ("theta_f_cos2", J::List(vec![J::Int(nf), J::Int(df)])),
                            ("alpha_sin2", J::List(vec![J::Int(na), J::Int(da)])),
                            ("back_to_back", s(if pol.b2b_error { "ERROR" } else { "ALLOWED" })),
                            ("v_per_metre", J::Int(V_PER_METRE))])),
        ("matrix", J::List((0..3).map(|r| J::List((0..3).map(|c| J::Int(m[3 * r + c])).collect())).collect())),
        ("coverage", s("NOT_CHECKED")),
        ("owners", J::List(owners_sorted.iter().map(|o| s(o)).collect())),
        ("stacked", J::List(stacked_j)),
        ("stats", J::Obj(stats.0.iter().map(|(k, v)| (k.to_string(), J::Int(*v))).collect())),
        ("errors", J::List(errors)),
        ("status", s(status)),
    ]);
    let mut out = Vec::with_capacity(4096);
    enc(&report, &mut out);
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn div_round_is_correctly_rounded() {
        let w = W::from_i64;
        assert_eq!(div_round(w(1), w(3)), 1.0 / 3.0);
        assert_eq!(div_round(w(-7), w(2)), -3.5);
        assert_eq!(div_round(w(0), w(-5)).to_bits(), 0.0f64.to_bits());
        // ties to even: (2^53 + 1) / 1 -> 2^53, (2^53 + 3) / 1 -> 2^53 + 4
        assert_eq!(div_round(w((1 << 53) + 1), w(1)), 9007199254740992.0);
        assert_eq!(div_round(w((1 << 53) + 3), w(1)), 9007199254740996.0);
        // just above a tie (sticky bit): (2^54 + 2 + 1/3) -> rounds up
        assert_eq!(div_round(w(3 * ((1 << 54) + 2) + 1), w(3)), 18014398509481988.0);
        let mut s = 1u64;
        for _ in 0..20000 {
            s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let a = (s >> 11) as i64 - (1 << 52);
            s = s.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let b = ((s >> 40) as i64 + 1) * if s & 1 == 1 { -1 } else { 1 };
            // both operands exact in f64 and the IEEE quotient is correctly rounded
            assert_eq!(div_round(w(a), w(b)).to_bits(), (a as f64 / b as f64).to_bits(), "{a}/{b}");
        }
    }

    #[test]
    fn v_to_mm_rounds_half_to_even_like_python() {
        // find x with x * 1000 / 2^29 == k + 0.5 exactly, then Python round(): 2.5 -> 2, 3.5 -> 4, -2.5 -> -2
        for (half, want) in [(2.5f64, 2i64), (3.5, 4), (-2.5, -2), (0.5, 0)] {
            let mut x = half * 536870912.0 / 1000.0;
            let mut k = 0;
            while x * 1000.0 / 536870912.0 != half {
                x = f64::from_bits(if x * 1000.0 / 536870912.0 < half { x.to_bits() + 1 } else { x.to_bits() - 1 });
                k += 1;
                assert!(k < 64, "no exact tie found near {half}");
            }
            assert_eq!(v_to_mm(x).unwrap(), want, "{half}");
        }
        assert!(v_to_mm(f64::INFINITY).is_err() && v_to_mm(f64::NAN).is_err());
    }

    #[test]
    fn string_escaping_matches_python_json() {
        let mut o = Vec::new();
        enc_str("a\"b\\c\n\u{1}\u{7f}é", &mut o);
        assert_eq!(String::from_utf8(o).unwrap(), "\"a\\\"b\\\\c\\n\\u0001\u{7f}é\"");
    }
}
