//! Coarse batch C ABI (cdylib). One call per batch, never per point/feature. All functions return an i32 Status
//! (0 = OK). Panics never cross the boundary: they are caught and mapped to Overflow (wide-int overflow) or Panic.
//! Pointer contract (enforced by the ctypes wrapper tools/native/o3e_native.py): every pointer is valid, aligned and
//! C-contiguous for the stated number of elements; output buffers do not alias inputs. `n == 0` allows null pointers.
#![allow(clippy::missing_safety_doc)]

use crate::{canon, coords, gate, identity, predicates as pr, sweep, Status};
use std::panic::{catch_unwind, AssertUnwindSafe};

pub const ABI_VERSION: u32 = 1;
pub const DIGEST_LEN: usize = 71; // "sha256:" + 64 lowercase hex

fn guard(f: impl FnOnce() -> Result<(), Status>) -> i32 {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(Ok(())) => Status::Ok as i32,
        Ok(Err(s)) => s as i32,
        Err(p) => {
            let msg = p
                .downcast_ref::<&str>()
                .map(|s| s.to_string())
                .or_else(|| p.downcast_ref::<String>().cloned())
                .unwrap_or_default();
            if msg.contains("overflow") {
                Status::Overflow as i32
            } else {
                Status::Panic as i32
            }
        }
    }
}

unsafe fn sl<'a, T>(p: *const T, n: usize) -> &'a [T] {
    if n == 0 {
        &[]
    } else {
        std::slice::from_raw_parts(p, n)
    }
}

unsafe fn sl_mut<'a, T>(p: *mut T, n: usize) -> &'a mut [T] {
    if n == 0 {
        &mut []
    } else {
        std::slice::from_raw_parts_mut(p, n)
    }
}

unsafe fn put_digest(out: *mut u8, d: &str) {
    debug_assert_eq!(d.len(), DIGEST_LEN);
    std::ptr::copy_nonoverlapping(d.as_ptr(), out, DIGEST_LEN);
}

unsafe fn frame(origin: *const i64, basis: *const f64, max_extent_mm: i64) -> Result<coords::Frame, Status> {
    let o = sl(origin, 3);
    let b = sl(basis, 9);
    coords::Frame::new([o[0], o[1], o[2]], b.try_into().unwrap(), max_extent_mm)
}

#[no_mangle]
pub extern "C" fn o3e_abi_version() -> u32 {
    ABI_VERSION
}

// ---- coordinates -------------------------------------------------------------------------------------------------
#[no_mangle]
pub unsafe extern "C" fn o3e_quantize_ecef(xyz: *const f64, n_values: usize, out: *mut i64) -> i32 {
    guard(|| coords::quantize_ecef(sl(xyz, n_values), sl_mut(out, n_values)))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_quantize_ecef_int(xyz: *const i64, n_values: usize, out: *mut i64) -> i32 {
    guard(|| coords::quantize_ecef_int(sl(xyz, n_values), sl_mut(out, n_values)))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_dequantize_ecef(k: *const i64, n_values: usize, out: *mut f64) -> i32 {
    guard(|| coords::dequantize_ecef(sl(k, n_values), sl_mut(out, n_values)))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_local_to_ecef_q(origin: *const i64, basis: *const f64, max_extent_mm: i64,
                                             loc: *const f64, n_values: usize, out: *mut i64) -> i32 {
    guard(|| frame(origin, basis, max_extent_mm)?.local_to_ecef_q(sl(loc, n_values), sl_mut(out, n_values)))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_ecef_q_to_local(origin: *const i64, basis: *const f64, max_extent_mm: i64,
                                             k: *const i64, n_values: usize, out: *mut f64) -> i32 {
    guard(|| frame(origin, basis, max_extent_mm)?.ecef_q_to_local(sl(k, n_values), sl_mut(out, n_values)))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_frame_matrix(basis: *const f64, out: *mut i64) -> i32 {
    guard(|| {
        let m = coords::frame_matrix(sl(basis, 9).try_into().unwrap())?;
        sl_mut(out, 9).copy_from_slice(&m);
        Ok(())
    })
}

#[no_mangle]
pub unsafe extern "C" fn o3e_mm_to_v(mm: i64, out: *mut i64) -> i32 {
    guard(|| {
        *out = coords::mm_to_v(mm);
        Ok(())
    })
}

#[no_mangle]
pub unsafe extern "C" fn o3e_geodetic_to_ecef(lat: *const f64, lon: *const f64, h: *const f64, n: usize,
                                              out: *mut f64) -> i32 {
    guard(|| coords::geodetic_to_ecef(sl(lat, n), sl(lon, n), sl(h, n), sl_mut(out, 3 * n)))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_ecef_to_geodetic(xyz: *const f64, n_values: usize, out: *mut f64) -> i32 {
    guard(|| coords::ecef_to_geodetic(sl(xyz, n_values), sl_mut(out, n_values)))
}

// ---- canonical encoding / digests -------------------------------------------------------------------------------
/// n byte strings data[offsets[i]..offsets[i+1]] -> n tagged digests (DIGEST_LEN bytes each).
#[no_mangle]
pub unsafe extern "C" fn o3e_digest_bytes_batch(data: *const u8, offsets: *const u64, n: usize,
                                                out: *mut u8) -> i32 {
    guard(|| {
        let off = sl(offsets, n + 1);
        let total = off[n] as usize;
        let d = sl(data, total);
        for i in 0..n {
            let (a, b) = (off[i] as usize, off[i + 1] as usize);
            if a > b || b > total {
                return Err(Status::BadShape);
            }
            put_digest(out.add(i * DIGEST_LEN), &canon::digest_bytes(&d[a..b]));
        }
        Ok(())
    })
}

/// n JSON texts -> per-record status, canonical bytes (concatenated, out_offsets n+1) and digest_obj.
/// Returns BufferTooSmall (with out_offsets[n] = bytes needed) if out_cap is insufficient.
#[no_mangle]
pub unsafe extern "C" fn o3e_canonicalize_batch(data: *const u8, offsets: *const u64, n: usize,
                                                out_status: *mut i32, out_digest: *mut u8, out_buf: *mut u8,
                                                out_cap: usize, out_offsets: *mut u64) -> i32 {
    guard(|| {
        let off = sl(offsets, n + 1);
        let total = off[n] as usize;
        let d = sl(data, total);
        let st = sl_mut(out_status, n);
        let oo = sl_mut(out_offsets, n + 1);
        let buf = sl_mut(out_buf, out_cap);
        let mut pos = 0usize;
        let mut short = false;
        for i in 0..n {
            let (a, b) = (off[i] as usize, off[i + 1] as usize);
            if a > b || b > total {
                return Err(Status::BadShape);
            }
            oo[i] = pos as u64;
            match canon::canonicalize(&d[a..b]) {
                Ok(c) => {
                    st[i] = 0;
                    if !short && pos + c.len() <= out_cap {
                        buf[pos..pos + c.len()].copy_from_slice(&c);
                        put_digest(out_digest.add(i * DIGEST_LEN), &canon::digest_bytes(&c));
                    } else {
                        short = true;
                    }
                    pos += c.len();
                }
                Err(s) => st[i] = s as i32,
            }
        }
        oo[n] = pos as u64;
        if short {
            Err(Status::BufferTooSmall)
        } else {
            Ok(())
        }
    })
}

/// canon.array_digest for an integer array (kind b'i'/b'u', itemsize 1/2/4/8, little-endian C-order bytes).
#[no_mangle]
pub unsafe extern "C" fn o3e_array_digest(kind: u8, itemsize: usize, shape: *const u64, ndim: usize,
                                          data: *const u8, nbytes: usize, out: *mut u8) -> i32 {
    guard(|| {
        let dg = canon::array_digest(kind, itemsize, sl(shape, ndim), sl(data, nbytes))?;
        put_digest(out, &dg);
        Ok(())
    })
}

// ---- identity --------------------------------------------------------------------------------------------------
#[no_mangle]
pub unsafe extern "C" fn o3e_authority_valid(a: *const u8, len: usize) -> i32 {
    match std::str::from_utf8(sl(a, len)) {
        Ok(s) => identity::authority_valid(s) as i32,
        Err(_) => 0,
    }
}

/// Writes the fid (UTF-8) into out (capacity cap); *out_len = its length (also when BufferTooSmall).
#[no_mangle]
pub unsafe extern "C" fn o3e_format_fid(a: *const u8, len: usize, serial: i64, out: *mut u8, cap: usize,
                                        out_len: *mut usize) -> i32 {
    guard(|| {
        let s = std::str::from_utf8(sl(a, len)).map_err(|_| Status::BadArgument)?;
        let f = identity::format_fid(s, serial);
        *out_len = f.len();
        if f.len() > cap {
            return Err(Status::BufferTooSmall);
        }
        sl_mut(out, cap)[..f.len()].copy_from_slice(f.as_bytes());
        Ok(())
    })
}

#[no_mangle]
pub unsafe extern "C" fn o3e_genesis_head(a: *const u8, len: usize, out: *mut u8) -> i32 {
    guard(|| {
        let s = std::str::from_utf8(sl(a, len)).map_err(|_| Status::BadArgument)?;
        put_digest(out, &identity::genesis_head(s));
        Ok(())
    })
}

/// Ledger record bytes -> all chain heads (heads[0] = genesis); *out_n = number of heads (also when too small).
#[no_mangle]
pub unsafe extern "C" fn o3e_ledger_chain(data: *const u8, len: usize, out_heads: *mut u8, cap_heads: usize,
                                          out_n: *mut usize) -> i32 {
    guard(|| {
        let heads = identity::ledger_chain(sl(data, len))?;
        *out_n = heads.len();
        if heads.len() > cap_heads {
            return Err(Status::BufferTooSmall);
        }
        for (i, h) in heads.iter().enumerate() {
            put_digest(out_heads.add(i * DIGEST_LEN), h);
        }
        Ok(())
    })
}

// ---- exact predicates (read-only cross-check of compiler/ownership_exact.py) ---------------------------------------
pub const PRED_NONZERO: u32 = 0; //  3 rows: normal components
pub const PRED_FLAT: u32 = 1; //     1 row; params (num, den)
pub const PRED_PAIR_STEEP: u32 = 2; // 4 rows; params (num, den); needs b
pub const PRED_ORIENTS: u32 = 3; //  18 rows; needs b
pub const PRED_HEIGHTS: u32 = 4; //  15 rows; params (c); needs b
pub const PRED_TILT: u32 = 5; //     2 rows; params (D, Rn, P1, P2)
pub const PRED_ORIENT: u32 = 6; //   1 row: orient(T0, T1, T2) on (u, w)

pub fn pred_rows(kind: u32) -> Option<usize> {
    Some(match kind {
        PRED_NONZERO => 3,
        PRED_FLAT => 1,
        PRED_PAIR_STEEP => 4,
        PRED_ORIENTS => 18,
        PRED_HEIGHTS => 15,
        PRED_TILT => 2,
        PRED_ORIENT => 1,
        _ => return None,
    })
}

fn ratio_ok(num: i64, den: i64) -> bool {
    0 < num && num < den && den <= pr::RATIO_LIMIT
}

/// Exact signs, out layout (rows, n) like the Python _filtered output. a, b: (n, 3, 3) int64 V coordinates.
#[no_mangle]
pub unsafe extern "C" fn o3e_pred_signs(kind: u32, a: *const i64, b: *const i64, n: usize, params: *const i64,
                                        nparams: usize, out: *mut i8) -> i32 {
    guard(|| {
        let rows = pred_rows(kind).ok_or(Status::BadArgument)?;
        let av = sl(a, 9 * n);
        pr::check_tris(av)?;
        let needs_b = matches!(kind, PRED_PAIR_STEEP | PRED_ORIENTS | PRED_HEIGHTS);
        let bv = if needs_b { sl(b, 9 * n) } else { &[][..] };
        if needs_b {
            pr::check_tris(bv)?;
        }
        let p = sl(params, nparams);
        let want = match kind {
            PRED_FLAT | PRED_PAIR_STEEP => 2,
            PRED_HEIGHTS => 1,
            PRED_TILT => 4,
            _ => 0,
        };
        if p.len() != want {
            return Err(Status::BadArgument);
        }
        match kind {
            PRED_FLAT | PRED_PAIR_STEEP if !ratio_ok(p[0], p[1]) => return Err(Status::BadArgument),
            PRED_HEIGHTS if !(p[0] > -pr::C_LIMIT && p[0] < pr::C_LIMIT) => return Err(Status::BadArgument),
            PRED_TILT if !(0..1 << 49).contains(&p[0]) || !(0..1 << 50).contains(&p[1])
                || !(0..1 << 49).contains(&p[2]) || !(0..1 << 51).contains(&p[3]) => return Err(Status::BadArgument),
            _ => {}
        }
        let o = sl_mut(out, rows * n);
        for i in 0..n {
            let ta = pr::tri_at(av, i);
            let signs: Vec<i8> = match kind {
                PRED_NONZERO => pr::expr_nonzero(&ta).iter().map(|w| w.sign()).collect(),
                PRED_FLAT => pr::expr_flat(&ta, p[0], p[1]).iter().map(|w| w.sign()).collect(),
                PRED_PAIR_STEEP => pr::expr_pair_steep(&ta, &pr::tri_at(bv, i), p[0], p[1]).iter().map(|w| w.sign()).collect(),
                PRED_ORIENTS => pr::expr_orients(&ta, &pr::tri_at(bv, i)).iter().map(|w| w.sign()).collect(),
                PRED_HEIGHTS => pr::expr_heights(&ta, &pr::tri_at(bv, i), p[0]).iter().map(|w| w.sign()).collect(),
                PRED_TILT => pr::expr_tilt_exclusion(&ta, p[0], p[1], p[2], p[3]).iter().map(|w| w.sign()).collect(),
                PRED_ORIENT => vec![pr::orient(&ta[0], &ta[1], &ta[2]).sign()],
                _ => unreachable!(),
            };
            for (r, s) in signs.into_iter().enumerate() {
                o[r * n + i] = s;
            }
        }
        Ok(())
    })
}

/// F x F piece class for raw (u, w, h) triangle pairs: both are CCW-oriented first; -1 if either has zero projected
/// area (the gate skips those pairs), else 0 none / 1 conflict / 2 up / 3 down (Python _classify).
#[no_mangle]
pub unsafe extern "C" fn o3e_classify(a: *const i64, b: *const i64, n: usize, t_v: i64, out: *mut i8) -> i32 {
    guard(|| {
        let (av, bv) = (sl(a, 9 * n), sl(b, 9 * n));
        pr::check_tris(av)?;
        pr::check_tris(bv)?;
        if !(t_v > -pr::C_LIMIT && t_v < pr::C_LIMIT) {
            return Err(Status::BadArgument);
        }
        let o = sl_mut(out, n);
        for i in 0..n {
            let (ta, oka) = pr::ccw(&pr::tri_at(av, i));
            let (tb, okb) = pr::ccw(&pr::tri_at(bv, i));
            o[i] = if oka && okb { pr::classify(&ta, &tb, t_v) } else { -1 };
        }
        Ok(())
    })
}

unsafe fn put_stats(out: *mut u64, st: &gate::Stats) {
    if !out.is_null() {
        let o = std::slice::from_raw_parts_mut(out, 4);
        o.copy_from_slice(&[st.pairs, st.overlapping, st.height_exact, st.steep_exact]);
    }
}

/// RUST-2 gate kernel: classes of n CCW triangle pairs (a[i], b[i]); 0 none / 1 conflict / 2 up / 3 down.
/// float filter + exact 512-bit fallback; `stats` (nullable) receives 4 u64: pairs, overlapping, height_exact, steep_exact.
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_classify(a: *const i64, b: *const i64, n: usize, t_v: i64, nthreads: u32,
                                           out: *mut i8, stats: *mut u64) -> i32 {
    guard(|| {
        let st = gate::classify_arrays(sl(a, 9 * n), sl(b, 9 * n), n, t_v, nthreads as usize, sl_mut(out, n))?;
        put_stats(stats, &st);
        Ok(())
    })
}

/// RUST-2 gate kernel, no gather: pairs (n,2) int64 indices into tris (m,3,3) CCW triangles.
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_classify_idx(tris: *const i64, m: usize, pairs: *const i64, n: usize, t_v: i64,
                                               nthreads: u32, out: *mut i8, stats: *mut u64) -> i32 {
    guard(|| {
        let st = gate::classify_indexed(sl(tris, 9 * m), sl(pairs, 2 * n), t_v, nthreads as usize, sl_mut(out, n))?;
        put_stats(stats, &st);
        Ok(())
    })
}

/// RUST-2 gate kernel: steep-pair route per pair: out (n,3) int8 = [near-parallel 0/1, sign(dot), project-along-x 0/1].
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_steep(a: *const i64, b: *const i64, n: usize, num: i64, den: i64, nthreads: u32,
                                        out: *mut i8, stats: *mut u64) -> i32 {
    guard(|| {
        let st = gate::steep_arrays(sl(a, 9 * n), sl(b, 9 * n), n, num, den, nthreads as usize, sl_mut(out, 3 * n))?;
        put_stats(stats, &st);
        Ok(())
    })
}

/// RUST-3 candidate sweep: closed-box intersection pairs of different owners, equal to `_box_pairs`. lo/hi are (n,dim)
/// float64 (dim 2 or 3); owner (n,) int64. Pairs are written to `out` (cap,2) int64 sorted by (first, second); the
/// total pair count is stored in `*count` even when it exceeds `cap` (then nothing is written: retry with a larger cap).
#[no_mangle]
pub unsafe extern "C" fn o3e_box_pairs(lo: *const f64, hi: *const f64, n: usize, dim: usize, owner: *const i64,
                                       out: *mut i64, cap: usize, count: *mut u64) -> i32 {
    guard(|| {
        let v = sweep::box_pairs(sl(lo, n * dim), sl(hi, n * dim), dim, sl(owner, n))?;
        *count = v.len() as u64;
        if v.len() <= cap {
            let o = sl_mut(out, 2 * v.len());
            for (k, p) in v.iter().enumerate() {
                o[2 * k] = p[0];
                o[2 * k + 1] = p[1];
            }
        }
        Ok(())
    })
}

/// RUST-3: per pair of CCW triangles: class (0 none / 1 conflict / 2 up / 3 down), reported lo/hi (float64, bit-identical
/// to the Python `_classify`; meaningful when class != 0 and flag bit0 == 0) and the Python-stats parity counters.
/// `stats` (7 u64): pairs, overlapping, height_exact, steep_exact, orient_unc, height_unc, report_exact.
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_classify_full(a: *const i64, b: *const i64, n: usize, t_v: i64, nthreads: u32,
                                                cls: *mut i8, lo: *mut f64, hi: *mut f64, flags: *mut u8,
                                                stats: *mut u64) -> i32 {
    guard(|| {
        let st = gate::classify_full_arrays(sl(a, 9 * n), sl(b, 9 * n), n, t_v, nthreads as usize, sl_mut(cls, n),
                                            sl_mut(lo, n), sl_mut(hi, n), sl_mut(flags, n))?;
        if !stats.is_null() {
            std::slice::from_raw_parts_mut(stats, 7).copy_from_slice(&[st.pairs, st.overlapping, st.height_exact,
                st.steep_exact, st.orient_unc, st.height_unc, st.report_exact]);
        }
        Ok(())
    })
}
