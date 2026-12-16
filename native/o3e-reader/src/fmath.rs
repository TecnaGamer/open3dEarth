use crate::error::{Code, Result};
pub use libm::{atan2, cos, hypot, sin};
use std::cmp::Ordering;

pub fn js_round(x: f64) -> f64 {
    let t = x.trunc();
    let d = x - t;
    if d >= 0.5 {
        t + 1.
    } else if d < -0.5 {
        t - 1.
    } else {
        t
    }
}
pub fn js_min(x: f64, y: f64) -> f64 {
    if x.is_nan() || y.is_nan() {
        f64::NAN
    } else if x.total_cmp(&y).is_lt() {
        x
    } else {
        y
    }
}
pub fn js_max(x: f64, y: f64) -> f64 {
    if x.is_nan() || y.is_nan() {
        f64::NAN
    } else if x.total_cmp(&y).is_gt() {
        x
    } else {
        y
    }
}
pub fn compare(x: f64, y: f64) -> Result<Ordering> {
    x.partial_cmp(&y).ok_or(Code::NonFinite.at(0))
}

/// Fixed input sequence for the cross-target smoke test.
pub fn smoke() -> [u8; 32] {
    use sha2::{Digest, Sha256};
    let mut hash = Sha256::new();
    for i in 0..2_000_000 {
        let x = (f64::from(i) - 1_000_000.) / 7919.;
        let y = x * 0.375 + 0.25;
        let mixed = ((x * x + y * y).sqrt() / 3. - y.floor()) * x;
        for v in [sin(x), cos(x), atan2(y, x), hypot(x, y), mixed] {
            hash.update(v.to_le_bytes());
        }
    }
    hash.finalize().into()
}
