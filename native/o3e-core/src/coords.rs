//! Coordinate policy, ported from compiler/coordinates.py (the reference; see DESIGN_M0.md section 2).
//!
//! Authoritative position: int64 ECEF quanta, q = 2^-17 m, strict domain |k| < 2^40. Only correctly rounded IEEE
//! binary64 `+ - * /`, `floor` and round-half-even are used on the authoritative path, in the SAME written evaluation
//! order as the Python reference (no FMA, no reassociation), so results are bit-identical. Geodetic conversions use
//! libm transcendentals: frame tooling only, compared against Python with a documented tolerance, never bit-exact.
//!
//! Every batch function validates the WHOLE batch with the same precedence as the Python reference (shape, then
//! representability, then finiteness, then domain/extent) and fails the whole batch; `out` is unspecified on error.

use crate::Status;

pub const Q_EXP: i32 = -17;
/// metres per quantum, 2^-17 (exact).
pub const Q: f64 = 1.0 / 131072.0;
pub const K_LIMIT: i64 = 1 << 40;
const K_LIMIT_F: f64 = 1_099_511_627_776.0; // 2^40 exactly
const I53: i64 = 1 << 53;
pub const DEFAULT_MAX_EXTENT_MM: i64 = 8_192_000;
pub const MATRIX_SHIFT: i32 = 12;
pub const V_PER_METRE_LOG2: i32 = MATRIX_SHIFT - Q_EXP; // 29

// WGS 84 defining parameters, same expressions as the Python module.
pub const WGS84_A: f64 = 6378137.0;
pub const WGS84_F: f64 = 1.0 / 298.257223563;
pub const WGS84_E2: f64 = WGS84_F * (2.0 - WGS84_F);
pub const WGS84_B: f64 = WGS84_A * (1.0 - WGS84_F);
pub const WGS84_EP2: f64 = WGS84_E2 / (1.0 - WGS84_E2);

#[inline]
fn in_domain(k: i64) -> bool {
    k > -K_LIMIT && k < K_LIMIT // explicit two-sided comparison (no abs: abs(i64::MIN) overflows)
}

fn check_xyz_len(n: usize) -> Result<(), Status> {
    if n % 3 != 0 {
        Err(Status::BadShape)
    } else {
        Ok(())
    }
}

/// Absolute ECEF metres (float64) -> int64 quanta, round-half-even on the absolute grid.
/// Python: r = rint(a / Q); domain checked on r in float64 before the integer cast.
pub fn quantize_ecef(xyz: &[f64], out: &mut [i64]) -> Result<(), Status> {
    check_xyz_len(xyz.len())?;
    if out.len() != xyz.len() {
        return Err(Status::BadShape);
    }
    if !xyz.iter().all(|v| v.is_finite()) {
        return Err(Status::NonFinite);
    }
    for (o, &a) in out.iter_mut().zip(xyz) {
        let r = (a / Q).round_ties_even();
        if !(r > -K_LIMIT_F && r < K_LIMIT_F) {
            return Err(Status::OutOfDomain);
        }
        *o = r as i64; // exact: |r| < 2^40 and r is integral
    }
    Ok(())
}

/// Integer metres -> quanta (Python accepts int64 input when every |v| < 2^53, then converts to float64).
pub fn quantize_ecef_int(xyz: &[i64], out: &mut [i64]) -> Result<(), Status> {
    check_xyz_len(xyz.len())?;
    if !xyz.iter().all(|&v| v > -I53 && v < I53) {
        return Err(Status::NotRepresentable);
    }
    let f: Vec<f64> = xyz.iter().map(|&v| v as f64).collect();
    quantize_ecef(&f, out)
}

/// int64 quanta -> float64 metres. Exact (|k| < 2^40 < 2^53, q a power of two).
pub fn dequantize_ecef(k: &[i64], out: &mut [f64]) -> Result<(), Status> {
    if out.len() != k.len() {
        return Err(Status::BadShape);
    }
    if !k.iter().all(|&v| in_domain(v)) {
        return Err(Status::OutOfDomain);
    }
    for (o, &v) in out.iter_mut().zip(k) {
        *o = (v as f64) * Q;
    }
    Ok(())
}

/// A pinned local ENU frame (integer origin + float64 basis rows E, N, U). Orientation/orthonormality validation is
/// frame tooling and stays in Python (LocalFrame.__post_init__); this struct re-checks only domain, finiteness, extent.
#[derive(Clone, Copy, Debug)]
pub struct Frame {
    pub origin_q: [i64; 3],
    pub basis: [f64; 9], // row-major: basis[r*3 + c]
    pub max_extent_mm: i64,
}

impl Frame {
    pub fn new(origin_q: [i64; 3], basis: [f64; 9], max_extent_mm: i64) -> Result<Frame, Status> {
        if !origin_q.iter().all(|&v| in_domain(v)) {
            return Err(Status::OutOfDomain);
        }
        if !basis.iter().all(|v| v.is_finite()) {
            return Err(Status::NonFinite);
        }
        if !(max_extent_mm > 0 && max_extent_mm <= DEFAULT_MAX_EXTENT_MM) {
            return Err(Status::BadArgument);
        }
        Ok(Frame { origin_q, basis, max_extent_mm })
    }

    /// Python: self.max_extent_mm / 1000.0 (int exactly representable; one correctly rounded division).
    pub fn extent_m(&self) -> f64 {
        (self.max_extent_mm as f64) / 1000.0
    }

    /// Local ENU metres -> int64 ECEF quanta (LocalFrame.local_to_ecef_q). Same evaluation order:
    /// off = (e*b0c + n*b1c) + u*b2c; t = off/Q; f = floor(t); frac = t - f; base = o + f;
    /// round-half-even on the ABSOLUTE grid: up iff frac > 0.5 or (frac == 0.5 and base odd).
    pub fn local_to_ecef_q(&self, local_m: &[f64], out: &mut [i64]) -> Result<(), Status> {
        check_xyz_len(local_m.len())?;
        if out.len() != local_m.len() {
            return Err(Status::BadShape);
        }
        if !local_m.iter().all(|v| v.is_finite()) {
            return Err(Status::NonFinite);
        }
        let ext = self.extent_m();
        if local_m.iter().any(|v| v.abs() > ext) {
            return Err(Status::OutOfExtent);
        }
        let b = &self.basis;
        for (p, o) in local_m.chunks_exact(3).zip(out.chunks_exact_mut(3)) {
            let (e, n, u) = (p[0], p[1], p[2]);
            for c in 0..3 {
                let off = (e * b[c] + n * b[3 + c]) + u * b[6 + c];
                let t = off / Q;
                let f = t.floor();
                let frac = t - f;
                let base = self.origin_q[c] + (f as i64); // |origin| < 2^40, |f| < 2^41
                let up = frac > 0.5 || (frac == 0.5 && base % 2 != 0);
                o[c] = base + (up as i64);
            }
        }
        if !out.iter().all(|&v| in_domain(v)) {
            return Err(Status::OutOfDomain);
        }
        Ok(())
    }

    /// int64 ECEF quanta -> local ENU metres (LocalFrame.ecef_q_to_local). Domain check before shape (same order).
    pub fn ecef_q_to_local(&self, k: &[i64], out: &mut [f64]) -> Result<(), Status> {
        if !k.iter().all(|&v| in_domain(v)) {
            return Err(Status::OutOfDomain);
        }
        check_xyz_len(k.len())?;
        if out.len() != k.len() {
            return Err(Status::BadShape);
        }
        let b = &self.basis;
        let mut maxabs = 0.0f64;
        for (p, o) in k.chunks_exact(3).zip(out.chunks_exact_mut(3)) {
            let d = [
                ((p[0] - self.origin_q[0]) as f64) * Q,
                ((p[1] - self.origin_q[1]) as f64) * Q,
                ((p[2] - self.origin_q[2]) as f64) * Q,
            ];
            for r in 0..3 {
                let v = (d[0] * b[r * 3] + d[1] * b[r * 3 + 1]) + d[2] * b[r * 3 + 2];
                o[r] = v;
                maxabs = maxabs.max(v.abs());
            }
        }
        if maxabs > self.extent_m() + Q {
            return Err(Status::OutOfExtent);
        }
        Ok(())
    }
}

/// ownership_exact.frame_matrix: M = rint(basis * 2^12) as int64 (exact scaling, round-half-even).
pub fn frame_matrix(basis: &[f64; 9]) -> Result<[i64; 9], Status> {
    let mut m = [0i64; 9];
    for (o, &b) in m.iter_mut().zip(basis) {
        if !b.is_finite() || b.abs() > 2.0 {
            return Err(Status::OutOfDomain);
        }
        *o = (b * 4096.0).round_ties_even() as i64;
    }
    Ok(m)
}

/// ownership_exact.mm_to_v: (mm * 2^29 + 500) // 1000 (floor division, exact integers).
pub fn mm_to_v(mm: i64) -> i64 {
    let v = ((mm as i128) * (1i128 << V_PER_METRE_LOG2) + 500).div_euclid(1000);
    i64::try_from(v).expect("mm_to_v result exceeds int64")
}

// ---- geodetic tooling (libm; NOT bit-exact across implementations; documented tolerance) -------------------------
/// geodetic (deg, deg, m) -> ECEF metres; mirrors coordinates.geodetic_to_ecef expression by expression.
pub fn geodetic_to_ecef(lat_deg: &[f64], lon_deg: &[f64], h_m: &[f64], out: &mut [f64]) -> Result<(), Status> {
    let n = lat_deg.len();
    if lon_deg.len() != n || h_m.len() != n || out.len() != 3 * n {
        return Err(Status::BadShape);
    }
    for i in 0..n {
        let lat = lat_deg[i].to_radians();
        let lon = lon_deg[i].to_radians();
        let h = h_m[i];
        let (sl, cl) = (lat.sin(), lat.cos());
        let nn = WGS84_A / (1.0 - WGS84_E2 * sl * sl).sqrt();
        out[3 * i] = (nn + h) * cl * lon.cos();
        out[3 * i + 1] = (nn + h) * cl * lon.sin();
        out[3 * i + 2] = (nn * (1.0 - WGS84_E2) + h) * sl;
    }
    Ok(())
}

/// ECEF metres -> geodetic (deg, deg, m); Bowring, fixed 4 rounds (coordinates.ecef_to_geodetic).
pub fn ecef_to_geodetic(xyz: &[f64], out: &mut [f64]) -> Result<(), Status> {
    check_xyz_len(xyz.len())?;
    if out.len() != xyz.len() {
        return Err(Status::BadShape);
    }
    for (p, o) in xyz.chunks_exact(3).zip(out.chunks_exact_mut(3)) {
        let (x, y, z) = (p[0], p[1], p[2]);
        let lon = y.atan2(x);
        let pp = x.hypot(y);
        let mut beta = z.atan2((1.0 - WGS84_F) * pp);
        let mut lat = 0.0;
        for _ in 0..4 {
            // numpy `x ** 3` is libm pow(x, 3.0), not repeated multiplication
            lat = (z + WGS84_EP2 * WGS84_B * beta.sin().powf(3.0))
                .atan2(pp - WGS84_E2 * WGS84_A * beta.cos().powf(3.0));
            beta = ((1.0 - WGS84_F) * lat.sin()).atan2(lat.cos());
        }
        let sl = lat.sin();
        let h = pp * lat.cos() + z * sl - WGS84_A * (1.0 - WGS84_E2 * sl * sl).sqrt();
        o[0] = lat.to_degrees();
        o[1] = lon.to_degrees();
        o[2] = h;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn quantize_ties_half_even() {
        let mut out = [0i64; 3];
        quantize_ecef(&[0.5 * Q, 1.5 * Q, -0.5 * Q], &mut out).unwrap();
        assert_eq!(out, [0, 2, 0]);
        quantize_ecef(&[2.5 * Q, -1.5 * Q, -2.5 * Q], &mut out).unwrap();
        assert_eq!(out, [2, -2, -2]);
    }

    #[test]
    fn quantize_domain_is_strict() {
        let mut out = [0i64; 3];
        let lim = K_LIMIT_F * Q; // 2^23 m
        assert_eq!(quantize_ecef(&[lim, 0.0, 0.0], &mut out), Err(Status::OutOfDomain));
        assert_eq!(quantize_ecef(&[-lim, 0.0, 0.0], &mut out), Err(Status::OutOfDomain));
        quantize_ecef(&[lim - Q, 0.0, 0.0], &mut out).unwrap();
        assert_eq!(out[0], K_LIMIT - 1);
        // lim - Q/2 is a tie -> even neighbour 2^40 -> rejected
        assert_eq!(quantize_ecef(&[lim - Q / 2.0, 0.0, 0.0], &mut out), Err(Status::OutOfDomain));
        assert_eq!(quantize_ecef(&[f64::NAN, 0.0, 0.0], &mut out), Err(Status::NonFinite));
        assert_eq!(quantize_ecef(&[0.0, 0.0], &mut out[..2]), Err(Status::BadShape));
    }

    #[test]
    fn mm_to_v_matches_reference_formula() {
        assert_eq!(mm_to_v(0), 0);
        assert_eq!(mm_to_v(50), (50i64 * (1 << 29) + 500) / 1000);
        assert_eq!(mm_to_v(1_000_000), 1_000_000i64 * (1 << 29) / 1000);
    }
}
