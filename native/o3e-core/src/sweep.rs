//! RUST-3: native candidate generation ("box sweep") of the ownership gate: mirrors `ownership_exact._box_pairs`.
//!
//! Contract (one mechanism, equal to the Python reference as a SET and in ORDER): the output is every unordered pair
//! of boxes (a, b) that (1) belong to different owners and (2) intersect CLOSED in all `dim` dimensions
//! (lo[a] <= hi[b] and lo[b] <= hi[a], float64 comparisons, no tolerance), oriented so owner[first] <= owner[second]
//! (ties cannot occur), with both orientations of each pair collapsed, sorted lexicographically by (first, second).
//! Boxes with NaN are rejected (the Python reference would silently drop them; the gate never produces them), as is
//! lo > hi.
//!
//! Algorithm: uniform grid over (x, y). Each box is registered in every cell it covers (at most MAX_CELLS cells; larger
//! "big" boxes are compared against every box instead). Two intersecting boxes share the cell containing the
//! reference point (max lo_x, max lo_y); a pair is emitted only in that cell, so no de-duplication set is needed.
//! The grid only prunes: every emitted pair passes the exact closed-interval test on all dimensions.

use crate::Status;

const MAX_CELLS: i64 = 64;

pub fn box_pairs(lo: &[f64], hi: &[f64], dim: usize, owner: &[i64]) -> Result<Vec<[i64; 2]>, Status> {
    if dim != 2 && dim != 3 {
        return Err(Status::BadArgument);
    }
    let n = owner.len();
    if lo.len() != dim * n || hi.len() != dim * n || n > (u32::MAX as usize) {
        return Err(Status::BadShape);
    }
    for i in 0..n * dim {
        if !(lo[i].is_finite() && hi[i].is_finite()) {
            return Err(Status::NonFinite);
        }
        if lo[i] > hi[i] {
            return Err(Status::BadArgument);
        }
    }
    if n < 2 {
        return Ok(Vec::new());
    }
    let lx = |i: usize| lo[i * dim];
    let ly = |i: usize| lo[i * dim + 1];
    let hx = |i: usize| hi[i * dim];
    let hy = |i: usize| hi[i * dim + 1];
    let (mut x0, mut y0, mut x1, mut y1) = (f64::MAX, f64::MAX, f64::MIN, f64::MIN);
    let mut ext: Vec<f64> = Vec::with_capacity(n);
    for i in 0..n {
        x0 = x0.min(lx(i));
        y0 = y0.min(ly(i));
        x1 = x1.max(hx(i));
        y1 = y1.max(hy(i));
        ext.push((hx(i) - lx(i)).max(hy(i) - ly(i)));
    }
    // cell size: 2 x the 75th-percentile box extent, never finer than total_extent / 2^20 per axis
    let k = (n * 3 / 4).min(n - 1);
    ext.select_nth_unstable_by(k, |a, b| a.partial_cmp(b).unwrap());
    let total = (x1 - x0).max(y1 - y0);
    let cs = (2.0 * ext[k]).max(total / 1048576.0).max(1.0);
    let cell = |v: f64, o: f64| -> i64 { ((v - o) / cs).floor() as i64 };
    let key = |cx: i64, cy: i64| -> u64 { ((cx as u64) << 32) | (cy as u64) };

    let mut entries: Vec<(u64, u32)> = Vec::with_capacity(n + n / 2);
    let mut big: Vec<u32> = Vec::new();
    for i in 0..n {
        let (cx0, cx1, cy0, cy1) = (cell(lx(i), x0), cell(hx(i), x0), cell(ly(i), y0), cell(hy(i), y0));
        if (cx1 - cx0 + 1) * (cy1 - cy0 + 1) > MAX_CELLS {
            big.push(i as u32);
            continue;
        }
        for cx in cx0..=cx1 {
            for cy in cy0..=cy1 {
                entries.push((key(cx, cy), i as u32));
            }
        }
    }
    entries.sort_unstable();
    let mut out: Vec<[i64; 2]> = Vec::new();
    let test = |a: usize, b: usize| -> bool {
        if owner[a] == owner[b] {
            return false;
        }
        (0..dim).all(|d| lo[a * dim + d] <= hi[b * dim + d] && lo[b * dim + d] <= hi[a * dim + d])
    };
    let mut push = |a: usize, b: usize| {
        let (p, q) = if owner[a] > owner[b] { (b, a) } else { (a, b) };
        out.push([p as i64, q as i64]);
    };
    // small boxes: pairs inside each grid cell, emitted only in the cell of the reference point
    let mut s = 0;
    while s < entries.len() {
        let mut e = s + 1;
        while e < entries.len() && entries[e].0 == entries[s].0 {
            e += 1;
        }
        for p in s..e {
            for q in p + 1..e {
                let (a, b) = (entries[p].1 as usize, entries[q].1 as usize);
                if !test(a, b) {
                    continue;
                }
                let (rx, ry) = (lx(a).max(lx(b)), ly(a).max(ly(b)));
                if key(cell(rx, x0), cell(ry, y0)) == entries[s].0 {
                    push(a, b);
                }
            }
        }
        s = e;
    }
    // big boxes: (1) against the small boxes registered in the cells they cover (same reference-point rule), or against
    // every small box when the covered cell range is larger than a plain scan; (2) big x big once, brute force.
    let mut is_big = vec![false; n];
    for &b in &big {
        is_big[b as usize] = true;
    }
    for &bi in &big {
        let b = bi as usize;
        let (cx0, cx1, cy0, cy1) = (cell(lx(b), x0), cell(hx(b), x0), cell(ly(b), y0), cell(hy(b), y0));
        let ncell = (cx1 - cx0 + 1).saturating_mul(cy1 - cy0 + 1);
        if ncell > (n as i64) / 4 {
            for a in 0..n {
                if !is_big[a] && test(a, b) {
                    push(a, b);
                }
            }
            continue;
        }
        for cx in cx0..=cx1 {
            for cy in cy0..=cy1 {
                let k = key(cx, cy);
                let s0 = entries.partition_point(|e| e.0 < k);
                for e in &entries[s0..] {
                    if e.0 != k {
                        break;
                    }
                    let a = e.1 as usize;
                    if test(a, b) {
                        let (rx, ry) = (lx(a).max(lx(b)), ly(a).max(ly(b)));
                        if key(cell(rx, x0), cell(ry, y0)) == k {
                            push(a, b);
                        }
                    }
                }
            }
        }
    }
    for (p, &bp) in big.iter().enumerate() {
        for &bq in &big[p + 1..] {
            if test(bp as usize, bq as usize) {
                push(bp as usize, bq as usize);
            }
        }
    }
    out.sort_unstable();
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn brute(lo: &[f64], hi: &[f64], dim: usize, owner: &[i64]) -> Vec<[i64; 2]> {
        let n = owner.len();
        let mut v = Vec::new();
        for a in 0..n {
            for b in a + 1..n {
                if owner[a] != owner[b] && (0..dim).all(|d| lo[a * dim + d] <= hi[b * dim + d] && lo[b * dim + d] <= hi[a * dim + d]) {
                    let (p, q) = if owner[a] > owner[b] { (b, a) } else { (a, b) };
                    v.push([p as i64, q as i64]);
                }
            }
        }
        v.sort_unstable();
        v
    }

    fn rng(s: &mut u64) -> u64 {
        *s ^= *s << 13;
        *s ^= *s >> 7;
        *s ^= *s << 17;
        *s
    }

    #[test]
    fn equals_brute_force_random() {
        let mut s = 88172645463325252u64;
        for dim in [2usize, 3] {
            for &(n, span, ext) in &[(300usize, 50u64, 6u64), (500, 1000, 400), (400, 20, 20), (200, 4, 2)] {
                let (mut lo, mut hi, mut ow) = (vec![], vec![], vec![]);
                for i in 0..n {
                    for d in 0..dim {
                        let a = (rng(&mut s) % span) as f64;
                        let w = if rng(&mut s) % 7 == 0 { (rng(&mut s) % (ext * 10)) as f64 } else { (rng(&mut s) % ext) as f64 };
                        lo.push(a);
                        hi.push(a + w);
                        let _ = d;
                    }
                    ow.push((rng(&mut s) % 9) as i64 + (i as i64 % 2));
                }
                assert_eq!(box_pairs(&lo, &hi, dim, &ow).unwrap(), brute(&lo, &hi, dim, &ow));
            }
        }
    }

    #[test]
    fn touching_degenerate_and_extreme() {
        // touching edges/corners count (closed); point and segment boxes; coordinates near 2^45
        let big = (1u64 << 45) as f64;
        let lo = [0.0, 0.0, 1.0, 1.0, 2.0, 1.0, -big, -big, big - 1.0, big - 1.0, 5.0, 5.0];
        let hi = [1.0, 1.0, 2.0, 2.0, 2.0, 1.0, -big, -big, big, big, 5.0, 5.0];
        let ow = [0, 1, 2, 3, 4, 5];
        assert_eq!(box_pairs(&lo, &hi, 2, &ow).unwrap(), brute(&lo, &hi, 2, &ow));
        assert_eq!(box_pairs(&lo, &hi, 2, &[0, 0, 0, 0, 0, 0]).unwrap(), Vec::<[i64; 2]>::new());
    }

    #[test]
    fn rejects_nan_inf_and_inverted() {
        assert_eq!(box_pairs(&[f64::NAN, 0.0], &[1.0, 1.0], 2, &[0]), Err(Status::NonFinite));
        assert_eq!(box_pairs(&[0.0, 0.0, 0.0, 0.0], &[1.0, f64::INFINITY, 1.0, 1.0], 2, &[0, 1]), Err(Status::NonFinite));
        assert_eq!(box_pairs(&[2.0, 0.0], &[1.0, 1.0], 2, &[0]), Err(Status::BadArgument));
        assert_eq!(box_pairs(&[0.0], &[1.0], 2, &[0]), Err(Status::BadShape));
    }
}
