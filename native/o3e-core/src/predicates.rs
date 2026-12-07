//! READ-ONLY CROSS-CHECK of the exact integer predicates of compiler/ownership_exact.py (the authoritative gate,
//! which is NOT changed or replaced). Every sign is computed EXACTLY in 512-bit two's-complement integers (no float
//! filter), from the same polynomial expressions, so this is an independent oracle for the gate's filtered path.
//!
//! Input domain (the gate's own construction): V coordinates |v| < 2^45, so coordinate differences < 2^46, normal
//! components < 2^93, |N|^2 < 2^188, and every expression below is < 2^480 (bounds in docs/NATIVE_STRATEGY.md
//! section 4 / handoffs/RUST-1-final.md). Any overflow panics (caught at the FFI edge -> Status::Overflow); inputs
//! outside the domain are rejected before arithmetic.

use crate::Status;
use std::ops::{Add, Mul, Neg, Sub};

pub const V_LIMIT: i64 = 1 << 45;
pub const C_LIMIT: i64 = 1 << 45;
pub const RATIO_LIMIT: i64 = 1 << 24;

const N: usize = 8;

/// 512-bit two's-complement integer; every operation is overflow-checked (panics on overflow).
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct W([u64; N]);

impl W {
    pub fn from_i64(v: i64) -> W {
        let ext = if v < 0 { u64::MAX } else { 0 };
        let mut l = [ext; N];
        l[0] = v as u64;
        W(l)
    }
    #[inline]
    fn is_neg(&self) -> bool {
        self.0[N - 1] >> 63 == 1
    }
    pub fn sign(&self) -> i8 {
        if self.is_neg() {
            -1
        } else if self.0.iter().all(|&x| x == 0) {
            0
        } else {
            1
        }
    }
    fn wrapping_neg(self) -> W {
        let mut r = [0u64; N];
        let mut carry = 1u64;
        for i in 0..N {
            let (s, c) = (!self.0[i]).overflowing_add(carry);
            r[i] = s;
            carry = c as u64;
        }
        W(r)
    }
    /// (negative, magnitude limbs little-endian) (RUST-4: exact quotient rounding in validate.rs).
    pub(crate) fn sign_magnitude(self) -> (bool, [u64; N]) {
        (self.is_neg(), self.magnitude())
    }
    fn magnitude(self) -> [u64; N] {
        if self.is_neg() {
            self.wrapping_neg().0
        } else {
            self.0
        }
    }
}

impl Add for W {
    type Output = W;
    fn add(self, o: W) -> W {
        let mut r = [0u64; N];
        let mut carry = false;
        for i in 0..N {
            let (s1, c1) = self.0[i].overflowing_add(o.0[i]);
            let (s2, c2) = s1.overflowing_add(carry as u64);
            r[i] = s2;
            carry = c1 || c2;
        }
        let r = W(r);
        assert!(!(self.is_neg() == o.is_neg() && r.is_neg() != self.is_neg()), "W add overflow");
        r
    }
}

impl Neg for W {
    type Output = W;
    fn neg(self) -> W {
        let r = self.wrapping_neg();
        assert!(!(self.is_neg() && r.is_neg()), "W neg overflow");
        r
    }
}

impl Sub for W {
    type Output = W;
    fn sub(self, o: W) -> W {
        self + (-o)
    }
}

impl Mul for W {
    type Output = W;
    fn mul(self, o: W) -> W {
        let (a, b) = (self.magnitude(), o.magnitude());
        // schoolbook over the USED limbs only (row i writes p[i..=i+lb]; p[i+lb] is still zero when row i runs)
        let used = |m: &[u64; N]| m.iter().rposition(|&x| x != 0).map_or(0, |k| k + 1);
        let (la, lb) = (used(&a), used(&b));
        let mut p = [0u64; 2 * N];
        for i in 0..la {
            let mut carry = 0u128;
            for j in 0..lb {
                let t = (a[i] as u128) * (b[j] as u128) + (p[i + j] as u128) + carry;
                p[i + j] = t as u64;
                carry = t >> 64;
            }
            p[i + lb] = carry as u64;
        }
        assert!(p[N..].iter().all(|&x| x == 0) && p[N - 1] >> 63 == 0, "W mul overflow");
        let mut r = [0u64; N];
        r.copy_from_slice(&p[..N]);
        let r = W(r);
        if self.is_neg() != o.is_neg() {
            r.wrapping_neg()
        } else {
            r
        }
    }
}

pub type Pt = [i64; 3];
pub type Tri = [Pt; 3];

#[inline]
fn l(v: i64) -> W {
    W::from_i64(v)
}

/// Python _orient on columns 0,1: (Q0-P0)(R1-P1) - (Q1-P1)(R0-P0). Differences in int64 first (exact in domain).
pub fn orient(p: &Pt, q: &Pt, r: &Pt) -> W {
    l(q[0] - p[0]) * l(r[1] - p[1]) - l(q[1] - p[1]) * l(r[0] - p[0])
}

/// Python _normal in (u, w, h) axis order.
pub fn normal(t: &Tri) -> [W; 3] {
    let a: Vec<W> = (0..3).map(|i| l(t[1][i] - t[0][i])).collect();
    let b: Vec<W> = (0..3).map(|i| l(t[2][i] - t[0][i])).collect();
    [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
}

pub fn expr_nonzero(t: &Tri) -> [W; 3] {
    normal(t)
}

/// den * N_h^2 - num * |N|^2 (>= 0: flat-ish)
pub fn expr_flat(t: &Tri, num: i64, den: i64) -> [W; 1] {
    let [nu, nw, nh] = normal(t);
    [l(den) * (nh * nh) - l(num) * (nu * nu + nw * nw + nh * nh)]
}

/// [par, dot, sx^2 - sy^2, dx^2 - dy^2]
pub fn expr_pair_steep(a: &Tri, b: &Tri, num: i64, den: i64) -> [W; 4] {
    let (na, nb) = (normal(a), normal(b));
    let cx = na[1] * nb[2] - na[2] * nb[1];
    let cy = na[2] * nb[0] - na[0] * nb[2];
    let cz = na[0] * nb[1] - na[1] * nb[0];
    let a2 = na[0] * na[0] + na[1] * na[1] + na[2] * na[2];
    let b2 = nb[0] * nb[0] + nb[1] * nb[1] + nb[2] * nb[2];
    let par = l(num) * (a2 * b2) - l(den) * (cx * cx + cy * cy + cz * cz);
    let dot = na[0] * nb[0] + na[1] * nb[1] + na[2] * nb[2];
    let (sx, sy) = (na[0] + nb[0], na[1] + nb[1]);
    let (dx, dy) = (na[0] - nb[0], na[1] - nb[1]);
    [par, dot, sx * sx - sy * sy, dx * dx - dy * dy]
}

/// 18 orients: oA[i][j] = orient(A_i, A_i+1, B_j), then oB[i][j] = orient(B_i, B_i+1, A_j), row-major.
pub fn expr_orients(a: &Tri, b: &Tri) -> [W; 18] {
    let mut out = [W::from_i64(0); 18];
    let mut k = 0;
    for (x, y) in [(a, b), (b, a)] {
        for i in 0..3 {
            for j in 0..3 {
                out[k] = orient(&x[i], &x[(i + 1) % 3], &y[j]);
                k += 1;
            }
        }
    }
    out
}

/// 15 height expressions (Python _expr_heights): EA_j, EB_j, then X[i*3+k] = p1*EA[i+1] - p2*EA[i].
pub fn expr_heights(a: &Tri, b: &Tri, c: i64) -> [W; 15] {
    let [nau, naw, nak] = normal(a);
    let [nbu, nbw, nbk] = normal(b);
    let ea: Vec<W> = (0..3)
        .map(|j| l(a[j][2] - b[0][2] - c) * nbk + nbu * l(a[j][0] - b[0][0]) + nbw * l(a[j][1] - b[0][1]))
        .collect();
    let eb: Vec<W> = (0..3)
        .map(|j| l(a[0][2] - b[j][2] - c) * nak - nau * l(b[j][0] - a[0][0]) - naw * l(b[j][1] - a[0][1]))
        .collect();
    let mut out = [W::from_i64(0); 15];
    out[..3].copy_from_slice(&ea);
    out[3..6].copy_from_slice(&eb);
    for i in 0..3 {
        for k in 0..3 {
            let p1 = orient(&b[k], &b[(k + 1) % 3], &a[i]);
            let p2 = orient(&b[k], &b[(k + 1) % 3], &a[(i + 1) % 3]);
            out[6 + 3 * i + k] = p1 * ea[(i + 1) % 3] - p2 * ea[i];
        }
    }
    out
}

/// [X, X^2 - P1 P2 |N|^4], X = D N_h^2 - Rn |N|^2 (Python _expr_tilt_exclusion).
pub fn expr_tilt_exclusion(t: &Tri, d: i64, rn: i64, p1: i64, p2: i64) -> [W; 2] {
    let [nu, nw, nh] = normal(t);
    let n2 = nu * nu + nw * nw + nh * nh;
    let x = l(d) * (nh * nh) - l(rn) * n2;
    [x, x * x - l(p1) * (l(p2) * (n2 * n2))]
}

// ---- decision-level composition (F x F piece classification), mirrors _ccw/_overlap/_validity/_piece_signs/_classify
/// CCW orientation in (u,w): returns (oriented triangle, ok = nonzero projected area).
pub fn ccw(t: &Tri) -> (Tri, bool) {
    let s = orient(&t[0], &t[1], &t[2]).sign();
    if s < 0 {
        ([t[0], t[2], t[1]], true)
    } else {
        (*t, s != 0)
    }
}

/// Class of a CCW pair: 0 no positive-area overlap, 1 conflict, 2 up (f > T at every candidate), 3 down.
pub fn classify(a: &Tri, b: &Tri, t_v: i64) -> i8 {
    let o: Vec<i8> = expr_orients(a, b).iter().map(W::sign).collect();
    let oa = |i: usize, j: usize| o[i * 3 + j];
    let ob = |i: usize, j: usize| o[9 + i * 3 + j];
    for i in 0..3 {
        if (0..3).all(|j| oa(i, j) <= 0) || (0..3).all(|j| ob(i, j) <= 0) {
            return 0;
        }
    }
    let mut valid = [false; 15];
    for j in 0..3 {
        valid[j] = (0..3).all(|k| ob(k, j) >= 0);
        valid[3 + j] = (0..3).all(|k| oa(k, j) >= 0);
    }
    for i in 0..3 {
        for k in 0..3 {
            let (p1, p2) = (ob(k, i) as i16, ob(k, (i + 1) % 3) as i16);
            let (q1, q2) = (oa(i, k) as i16, oa(i, (k + 1) % 3) as i16);
            valid[6 + 3 * i + k] = p1 * p2 <= 0 && q1 * q2 <= 0 && !(p1 == 0 && p2 == 0);
        }
    }
    let piece = |c: i64| -> [i8; 15] {
        let mut s: [i8; 15] = expr_heights(a, b, c).map(|w| w.sign());
        for i in 0..3 {
            for k in 0..3 {
                let (p1, p2) = (ob(k, i), ob(k, (i + 1) % 3));
                let den = if p1 != 0 { p1 } else { -p2 };
                s[6 + 3 * i + k] *= den;
            }
        }
        s
    };
    let (s_hi, s_lo) = (piece(t_v), piece(-t_v));
    let up = !(0..15).any(|r| valid[r] && s_hi[r] <= 0);
    let down = !(0..15).any(|r| valid[r] && s_lo[r] >= 0);
    if up {
        2
    } else if down {
        3
    } else {
        1
    }
}

pub fn check_tris(v: &[i64]) -> Result<(), Status> {
    if v.len() % 9 != 0 {
        return Err(Status::BadShape);
    }
    if !v.iter().all(|&x| x > -V_LIMIT && x < V_LIMIT) {
        return Err(Status::OutOfDomain);
    }
    Ok(())
}

pub fn tri_at(v: &[i64], i: usize) -> Tri {
    let s = &v[i * 9..i * 9 + 9];
    [[s[0], s[1], s[2]], [s[3], s[4], s[5]], [s[6], s[7], s[8]]]
}

#[cfg(test)]
mod tests {
    use super::*;

    fn to_i128(w: W) -> i128 {
        // valid only when the value fits in i128
        let neg = w.is_neg();
        let m = w.magnitude();
        assert!(m[2..].iter().all(|&x| x == 0));
        let v = (m[0] as i128) | ((m[1] as i128) << 64);
        if neg {
            -v
        } else {
            v
        }
    }

    #[test]
    fn wide_int_matches_i128() {
        let vals: [i64; 9] = [0, 1, -1, 7, -13, i64::MAX >> 1, -(i64::MAX >> 1), (1 << 45) - 1, -(1 << 45) + 1];
        for &a in &vals {
            for &b in &vals {
                let (x, y) = (W::from_i64(a), W::from_i64(b));
                assert_eq!(to_i128(x + y), a as i128 + b as i128);
                assert_eq!(to_i128(x - y), a as i128 - b as i128);
                assert_eq!(to_i128(x * y), a as i128 * b as i128);
                assert_eq!((x * y).sign() as i128, (a as i128 * b as i128).signum());
            }
        }
    }

    #[test]
    fn wide_int_large_products_and_overflow() {
        // (2^62)^8 = 2^496 fits; 2^62^9 overflows
        let mut x = W::from_i64(1 << 62);
        for _ in 0..7 {
            x = x * W::from_i64(1 << 62);
        }
        assert_eq!(x.sign(), 1);
        assert_eq!((-x).sign(), -1);
        assert_eq!((x - x).sign(), 0);
        let r = std::panic::catch_unwind(|| x * W::from_i64(1 << 62));
        assert!(r.is_err());
    }

    #[test]
    fn worst_case_domain_does_not_overflow() {
        let m = V_LIMIT - 1;
        let a: Tri = [[-m, -m, -m], [m, -m, m], [-m, m, m]];
        let b: Tri = [[m, m, -m], [-m, m, m], [m, -m, -m]];
        let r = RATIO_LIMIT;
        let _ = expr_pair_steep(&a, &b, r - 1, r);
        let _ = expr_heights(&a, &b, C_LIMIT - 1);
        let _ = expr_tilt_exclusion(&a, r * r, 2 * r * r, r * r, 4 * r * r);
    }
}
