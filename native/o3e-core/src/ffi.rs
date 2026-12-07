//! Coarse batch C ABI (cdylib). One call per batch, never per point/feature. All functions return an i32 Status
//! (0 = OK). Panics never cross the boundary: they are caught and mapped to Overflow (wide-int overflow) or Panic.
//! Pointer contract: see "buffer contract" below (null/alignment/length/aliasing are checked per call; liveness,
//! initialization and exclusivity are the caller's obligations). A count of 0 allows a null pointer.
//! ABI v2 (RUST-3c): every gate-kernel buffer is passed with its element count, which must equal the count the kernel
//! derives from the problem size (`sized`, BadShape otherwise); RUST-1 functions keep the v1 argument lists.
#![allow(clippy::missing_safety_doc)]

use crate::{canon, coords, gate, identity, predicates as pr, sweep, validate, Status};
use std::panic::{catch_unwind, AssertUnwindSafe};

pub const ABI_VERSION: u32 = 2; // v2 (RUST-3c): gate kernels take an element count per buffer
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

// ---- buffer contract (RUST-3b, reviews/R-RUST3.md) --------------------------------------------------------------
// Checked here for every buffer, before any slice is formed: non-null and aligned for its element type when the element
// count is > 0 (count 0: the pointer is ignored and may be null); element count * size and the end address fit
// (checked arithmetic -> BadShape); output buffers overlap no other buffer of the call (gate kernels: -> BadArgument).
// CALLER CONTRACT (not checkable here): each buffer is live and readable for its stated length for the whole call,
// output buffers are initialized (any bit pattern of the element type) and not accessed by anyone else during the
// call, inputs are not mutated during the call. compiler/native_bridge.py enforces this side (zeroed outputs, owned
// C-contiguous aligned arrays, shapes/lengths checked before the call).

/// (address, byte length) of a buffer of `n` elements of T; validates null/alignment/size. (0, 0) for n == 0.
fn span<T>(p: *const T, n: usize) -> Result<(usize, usize), Status> {
    if n == 0 {
        return Ok((0, 0));
    }
    let (addr, size) = (p as usize, std::mem::size_of::<T>());
    if addr == 0 || addr % std::mem::align_of::<T>() != 0 {
        return Err(Status::BadArgument);
    }
    let bytes = n.checked_mul(size).ok_or(Status::BadShape)?;
    if bytes > isize::MAX as usize || addr.checked_add(bytes).is_none() {
        return Err(Status::BadShape);
    }
    Ok((addr, bytes))
}

/// Checked element count a * b.
fn mul(a: usize, b: usize) -> Result<usize, Status> {
    a.checked_mul(b).ok_or(Status::BadShape)
}

/// No output byte range overlaps an input range or another output range (empty ranges never overlap).
fn no_alias(outs: &[(usize, usize)], ins: &[(usize, usize)]) -> Result<(), Status> {
    let ov = |a: (usize, usize), b: (usize, usize)| a.1 != 0 && b.1 != 0 && a.0 < b.0 + b.1 && b.0 < a.0 + a.1;
    for (i, &o) in outs.iter().enumerate() {
        if ins.iter().any(|&x| ov(o, x)) || outs[i + 1..].iter().any(|&x| ov(o, x)) {
            return Err(Status::BadArgument);
        }
    }
    Ok(())
}

unsafe fn sl<'a, T>(p: *const T, n: usize) -> Result<&'a [T], Status> {
    span(p, n)?;
    Ok(if n == 0 { &[] } else { std::slice::from_raw_parts(p, n) })
}

unsafe fn sl_mut<'a, T>(p: *mut T, n: usize) -> Result<&'a mut [T], Status> {
    span(p as *const T, n)?;
    Ok(if n == 0 { &mut [] } else { std::slice::from_raw_parts_mut(p, n) })
}

/// A single required output scalar.
unsafe fn one<'a, T>(p: *mut T) -> Result<&'a mut T, Status> {
    span(p as *const T, 1)?;
    Ok(&mut *p)
}

unsafe fn put_digest(out: *mut u8, d: &str) -> Result<(), Status> {
    debug_assert_eq!(d.len(), DIGEST_LEN);
    sl_mut(out, DIGEST_LEN)?.copy_from_slice(d.as_bytes());
    Ok(())
}

unsafe fn frame(origin: *const i64, basis: *const f64, max_extent_mm: i64) -> Result<coords::Frame, Status> {
    let o = sl(origin, 3)?;
    let b = sl(basis, 9)?;
    coords::Frame::new([o[0], o[1], o[2]], b.try_into().unwrap(), max_extent_mm)
}

#[no_mangle]
pub extern "C" fn o3e_abi_version() -> u32 {
    ABI_VERSION
}

// ---- coordinates -------------------------------------------------------------------------------------------------
#[no_mangle]
pub unsafe extern "C" fn o3e_quantize_ecef(xyz: *const f64, n_values: usize, out: *mut i64) -> i32 {
    guard(|| coords::quantize_ecef(sl(xyz, n_values)?, sl_mut(out, n_values)?))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_quantize_ecef_int(xyz: *const i64, n_values: usize, out: *mut i64) -> i32 {
    guard(|| coords::quantize_ecef_int(sl(xyz, n_values)?, sl_mut(out, n_values)?))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_dequantize_ecef(k: *const i64, n_values: usize, out: *mut f64) -> i32 {
    guard(|| coords::dequantize_ecef(sl(k, n_values)?, sl_mut(out, n_values)?))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_local_to_ecef_q(origin: *const i64, basis: *const f64, max_extent_mm: i64,
                                             loc: *const f64, n_values: usize, out: *mut i64) -> i32 {
    guard(|| frame(origin, basis, max_extent_mm)?.local_to_ecef_q(sl(loc, n_values)?, sl_mut(out, n_values)?))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_ecef_q_to_local(origin: *const i64, basis: *const f64, max_extent_mm: i64,
                                             k: *const i64, n_values: usize, out: *mut f64) -> i32 {
    guard(|| frame(origin, basis, max_extent_mm)?.ecef_q_to_local(sl(k, n_values)?, sl_mut(out, n_values)?))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_frame_matrix(basis: *const f64, out: *mut i64) -> i32 {
    guard(|| {
        let m = coords::frame_matrix(sl(basis, 9)?.try_into().unwrap())?;
        sl_mut(out, 9)?.copy_from_slice(&m);
        Ok(())
    })
}

#[no_mangle]
pub unsafe extern "C" fn o3e_mm_to_v(mm: i64, out: *mut i64) -> i32 {
    guard(|| {
        *one(out)? = coords::mm_to_v(mm);
        Ok(())
    })
}

#[no_mangle]
pub unsafe extern "C" fn o3e_geodetic_to_ecef(lat: *const f64, lon: *const f64, h: *const f64, n: usize,
                                              out: *mut f64) -> i32 {
    guard(|| coords::geodetic_to_ecef(sl(lat, n)?, sl(lon, n)?, sl(h, n)?, sl_mut(out, 3 * n)?))
}

#[no_mangle]
pub unsafe extern "C" fn o3e_ecef_to_geodetic(xyz: *const f64, n_values: usize, out: *mut f64) -> i32 {
    guard(|| coords::ecef_to_geodetic(sl(xyz, n_values)?, sl_mut(out, n_values)?))
}

// ---- canonical encoding / digests -------------------------------------------------------------------------------
/// n byte strings data[offsets[i]..offsets[i+1]] -> n tagged digests (DIGEST_LEN bytes each).
#[no_mangle]
pub unsafe extern "C" fn o3e_digest_bytes_batch(data: *const u8, offsets: *const u64, n: usize,
                                                out: *mut u8) -> i32 {
    guard(|| {
        let off = sl(offsets, n + 1)?;
        let total = off[n] as usize;
        let d = sl(data, total)?;
        for i in 0..n {
            let (a, b) = (off[i] as usize, off[i + 1] as usize);
            if a > b || b > total {
                return Err(Status::BadShape);
            }
            put_digest(out.add(i * DIGEST_LEN), &canon::digest_bytes(&d[a..b]))?;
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
        let off = sl(offsets, n + 1)?;
        let total = off[n] as usize;
        let d = sl(data, total)?;
        let st = sl_mut(out_status, n)?;
        let oo = sl_mut(out_offsets, n + 1)?;
        let buf = sl_mut(out_buf, out_cap)?;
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
                        put_digest(out_digest.add(i * DIGEST_LEN), &canon::digest_bytes(&c))?;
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
        let dg = canon::array_digest(kind, itemsize, sl(shape, ndim)?, sl(data, nbytes)?)?;
        put_digest(out, &dg)?;
        Ok(())
    })
}

// ---- identity --------------------------------------------------------------------------------------------------
#[no_mangle]
pub unsafe extern "C" fn o3e_authority_valid(a: *const u8, len: usize) -> i32 {
    match sl(a, len).ok().map(std::str::from_utf8) {
        Some(Ok(s)) => identity::authority_valid(s) as i32,
        _ => 0,
    }
}

/// Writes the fid (UTF-8) into out (capacity cap); *out_len = its length (also when BufferTooSmall).
#[no_mangle]
pub unsafe extern "C" fn o3e_format_fid(a: *const u8, len: usize, serial: i64, out: *mut u8, cap: usize,
                                        out_len: *mut usize) -> i32 {
    guard(|| {
        let s = std::str::from_utf8(sl(a, len)?).map_err(|_| Status::BadArgument)?;
        let f = identity::format_fid(s, serial);
        *one(out_len)? = f.len();
        if f.len() > cap {
            return Err(Status::BufferTooSmall);
        }
        sl_mut(out, cap)?[..f.len()].copy_from_slice(f.as_bytes());
        Ok(())
    })
}

#[no_mangle]
pub unsafe extern "C" fn o3e_genesis_head(a: *const u8, len: usize, out: *mut u8) -> i32 {
    guard(|| {
        let s = std::str::from_utf8(sl(a, len)?).map_err(|_| Status::BadArgument)?;
        put_digest(out, &identity::genesis_head(s))?;
        Ok(())
    })
}

/// Ledger record bytes -> all chain heads (heads[0] = genesis); *out_n = number of heads (also when too small).
#[no_mangle]
pub unsafe extern "C" fn o3e_ledger_chain(data: *const u8, len: usize, out_heads: *mut u8, cap_heads: usize,
                                          out_n: *mut usize) -> i32 {
    guard(|| {
        let heads = identity::ledger_chain(sl(data, len)?)?;
        *one(out_n)? = heads.len();
        if heads.len() > cap_heads {
            return Err(Status::BufferTooSmall);
        }
        for (i, h) in heads.iter().enumerate() {
            put_digest(out_heads.add(i * DIGEST_LEN), h)?;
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
/// ABI v2: every buffer carries its element count, checked against the count derived here: a_len = 9n, b_len = 9n for
/// the kinds that take b (else 0), params_len = the kind's parameter count, out_len = pred_rows(kind) * n.
#[no_mangle]
pub unsafe extern "C" fn o3e_pred_signs(kind: u32, a: *const i64, a_len: usize, b: *const i64, b_len: usize, n: usize,
                                        params: *const i64, params_len: usize, out: *mut i8, out_len: usize) -> i32 {
    guard(|| {
        let rows = pred_rows(kind).ok_or(Status::BadArgument)?;
        let needs_b = matches!(kind, PRED_PAIR_STEEP | PRED_ORIENTS | PRED_HEIGHTS);
        let m9 = mul(9, n)?;
        let want_p = match kind {
            PRED_FLAT | PRED_PAIR_STEEP => 2,
            PRED_HEIGHTS => 1,
            PRED_TILT => 4,
            _ => 0,
        };
        let no = mul(rows, n)?;
        no_alias(&[sized(out as *const i8, out_len, no)?],
                 &[sized(a, a_len, m9)?, sized(b, b_len, if needs_b { m9 } else { 0 })?,
                   sized(params, params_len, want_p)?])?;
        let av = sl(a, m9)?;
        pr::check_tris(av)?;
        let bv = if needs_b { sl(b, m9)? } else { &[][..] };
        if needs_b {
            pr::check_tris(bv)?;
        }
        let p = sl(params, want_p)?;
        match kind {
            PRED_FLAT | PRED_PAIR_STEEP if !ratio_ok(p[0], p[1]) => return Err(Status::BadArgument),
            PRED_HEIGHTS if !(p[0] > -pr::C_LIMIT && p[0] < pr::C_LIMIT) => return Err(Status::BadArgument),
            PRED_TILT if !(0..1 << 49).contains(&p[0]) || !(0..1 << 50).contains(&p[1])
                || !(0..1 << 49).contains(&p[2]) || !(0..1 << 51).contains(&p[3]) => return Err(Status::BadArgument),
            _ => {}
        }
        let o = sl_mut(out, no)?;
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
            if signs.len() != rows {
                return Err(Status::BadShape); // the row table and the expression list disagree: never write past
            }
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
        let m9 = mul(9, n)?;
        no_alias(&[span(out as *const i8, n)?], &[span(a, m9)?, span(b, m9)?])?;
        let (av, bv) = (sl(a, m9)?, sl(b, m9)?);
        pr::check_tris(av)?;
        pr::check_tris(bv)?;
        if !(t_v > -pr::C_LIMIT && t_v < pr::C_LIMIT) {
            return Err(Status::BadArgument);
        }
        let o = sl_mut(out, n)?;
        for i in 0..n {
            let (ta, oka) = pr::ccw(&pr::tri_at(av, i));
            let (tb, okb) = pr::ccw(&pr::tri_at(bv, i));
            o[i] = if oka && okb { pr::classify(&ta, &tb, t_v) } else { -1 };
        }
        Ok(())
    })
}

// ---- gate kernels, ABI v2 (RUST-3c) ---------------------------------------------------------------------------------
// Every buffer is (pointer, element count stated by the caller = its allocation). The kernel derives the count it needs
// from the problem size (n, m, dim, kind) and the fixed stats lengths below; `sized` rejects any difference (BadShape)
// before a span/slice is formed, so an inconsistent caller can never expose an undersized buffer.
pub const STATS_RUST2: usize = 4; // pairs, overlapping, height_exact, steep_exact
pub const STATS_FULL: usize = 7; //  + orient_unc, height_unc, report_exact

/// Checked span of a buffer whose stated element count must equal the derived one.
fn sized<T>(p: *const T, len: usize, want: usize) -> Result<(usize, usize), Status> {
    if len != want {
        return Err(Status::BadShape);
    }
    span(p, len)
}

/// RUST-2 gate kernel: classes of n CCW triangle pairs (a[i], b[i]); 0 none / 1 conflict / 2 up / 3 down.
/// float filter + exact 512-bit fallback; `stats` receives 4 u64: pairs, overlapping, height_exact, steep_exact.
/// Counts: a_len = b_len = 9n, out_len = n, stats_len = 4.
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_classify(a: *const i64, a_len: usize, b: *const i64, b_len: usize, n: usize, t_v: i64,
                                           nthreads: u32, out: *mut i8, out_len: usize, stats: *mut u64,
                                           stats_len: usize) -> i32 {
    guard(|| {
        let m9 = mul(9, n)?;
        no_alias(&[sized(out as *const i8, out_len, n)?, sized(stats as *const u64, stats_len, STATS_RUST2)?],
                 &[sized(a, a_len, m9)?, sized(b, b_len, m9)?])?;
        let st = gate::classify_arrays(sl(a, m9)?, sl(b, m9)?, n, t_v, nthreads as usize, sl_mut(out, n)?)?;
        sl_mut(stats, STATS_RUST2)?.copy_from_slice(&[st.pairs, st.overlapping, st.height_exact, st.steep_exact]);
        Ok(())
    })
}

/// RUST-2 gate kernel, no gather: pairs (n,2) int64 indices into tris (m,3,3) CCW triangles.
/// Counts: tris_len = 9m, pairs_len = 2n, out_len = n, stats_len = 4.
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_classify_idx(tris: *const i64, tris_len: usize, m: usize, pairs: *const i64,
                                               pairs_len: usize, n: usize, t_v: i64, nthreads: u32, out: *mut i8,
                                               out_len: usize, stats: *mut u64, stats_len: usize) -> i32 {
    guard(|| {
        let (m9, n2) = (mul(9, m)?, mul(2, n)?);
        no_alias(&[sized(out as *const i8, out_len, n)?, sized(stats as *const u64, stats_len, STATS_RUST2)?],
                 &[sized(tris, tris_len, m9)?, sized(pairs, pairs_len, n2)?])?;
        let st = gate::classify_indexed(sl(tris, m9)?, sl(pairs, n2)?, t_v, nthreads as usize, sl_mut(out, n)?)?;
        sl_mut(stats, STATS_RUST2)?.copy_from_slice(&[st.pairs, st.overlapping, st.height_exact, st.steep_exact]);
        Ok(())
    })
}

/// RUST-2 gate kernel: steep-pair route per pair: out (n,3) int8 = [near-parallel 0/1, sign(dot), project-along-x 0/1].
/// Counts: a_len = b_len = 9n, out_len = 3n, stats_len = 4.
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_steep(a: *const i64, a_len: usize, b: *const i64, b_len: usize, n: usize, num: i64,
                                        den: i64, nthreads: u32, out: *mut i8, out_len: usize, stats: *mut u64,
                                        stats_len: usize) -> i32 {
    guard(|| {
        let (m9, n3) = (mul(9, n)?, mul(3, n)?);
        no_alias(&[sized(out as *const i8, out_len, n3)?, sized(stats as *const u64, stats_len, STATS_RUST2)?],
                 &[sized(a, a_len, m9)?, sized(b, b_len, m9)?])?;
        let st = gate::steep_arrays(sl(a, m9)?, sl(b, m9)?, n, num, den, nthreads as usize, sl_mut(out, n3)?)?;
        sl_mut(stats, STATS_RUST2)?.copy_from_slice(&[st.pairs, st.overlapping, st.height_exact, st.steep_exact]);
        Ok(())
    })
}

/// RUST-3 candidate sweep: closed-box intersection pairs of different owners, equal to `_box_pairs`. lo/hi are (n,dim)
/// float64 (dim 2 or 3); owner (n,) int64. Pairs are written to `out` ((out_len/2),2) int64 sorted by (first, second);
/// the total pair count is stored in `count[0]` (required, also for n == 0) even when it exceeds the capacity
/// out_len/2 (then nothing is written: retry with a larger buffer).
/// Counts: lo_len = hi_len = n*dim, owner_len = n, out_len even (capacity in pairs = out_len/2), count_len = 1.
#[no_mangle]
pub unsafe extern "C" fn o3e_box_pairs(lo: *const f64, lo_len: usize, hi: *const f64, hi_len: usize, n: usize,
                                       dim: usize, owner: *const i64, owner_len: usize, out: *mut i64, out_len: usize,
                                       count: *mut u64, count_len: usize) -> i32 {
    guard(|| {
        let nd = mul(n, dim)?;
        if out_len % 2 != 0 {
            return Err(Status::BadShape);
        }
        let cap = out_len / 2;
        no_alias(&[sized(out as *const i64, out_len, out_len)?, sized(count as *const u64, count_len, 1)?],
                 &[sized(lo, lo_len, nd)?, sized(hi, hi_len, nd)?, sized(owner, owner_len, n)?])?;
        let cnt = one(count)?;
        let v = sweep::box_pairs(sl(lo, nd)?, sl(hi, nd)?, dim, sl(owner, n)?)?;
        *cnt = v.len() as u64;
        if v.len() <= cap {
            let o = sl_mut(out, 2 * v.len())?;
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
/// Counts: a_len = b_len = 9n, cls/lo/hi/flags_len = n, stats_len = 7. Outputs must not overlap each other or the
/// inputs (checked -> BadArgument).
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_classify_full(a: *const i64, a_len: usize, b: *const i64, b_len: usize, n: usize,
                                                t_v: i64, nthreads: u32, cls: *mut i8, cls_len: usize, lo: *mut f64,
                                                lo_len: usize, hi: *mut f64, hi_len: usize, flags: *mut u8,
                                                flags_len: usize, stats: *mut u64, stats_len: usize) -> i32 {
    guard(|| {
        let m9 = mul(9, n)?;
        no_alias(&[sized(cls as *const i8, cls_len, n)?, sized(lo as *const f64, lo_len, n)?,
                   sized(hi as *const f64, hi_len, n)?, sized(flags as *const u8, flags_len, n)?,
                   sized(stats as *const u64, stats_len, STATS_FULL)?], &[sized(a, a_len, m9)?, sized(b, b_len, m9)?])?;
        let st = gate::classify_full_arrays(sl(a, m9)?, sl(b, m9)?, n, t_v, nthreads as usize, sl_mut(cls, n)?,
                                            sl_mut(lo, n)?, sl_mut(hi, n)?, sl_mut(flags, n)?)?;
        sl_mut(stats, STATS_FULL)?.copy_from_slice(&[st.pairs, st.overlapping, st.height_exact, st.steep_exact,
                                                     st.orient_unc, st.height_unc, st.report_exact]);
        Ok(())
    })
}

// ---- RUST-4: the DIRECT gate entry point (whole validate; report bytes) ----------------------------------------------
pub const VALIDATE_POLICY_LEN: usize = 6; // coincide_mm, theta num, theta den, alpha num, alpha den, back_to_back (1 = ERROR)

/// Checked offsets table: `count + 1` non-decreasing u64 offsets from 0 to `total`, each a multiple of `unit`.
fn offsets(off: &[u64], total: usize, unit: u64) -> Result<Vec<usize>, Status> {
    if off.first() != Some(&0) || *off.last().unwrap() != total as u64 {
        return Err(Status::BadShape);
    }
    let mut v = Vec::with_capacity(off.len());
    for (k, &o) in off.iter().enumerate() {
        if o % unit != 0 || (k > 0 && o < off[k - 1]) {
            return Err(Status::BadShape);
        }
        v.push(o as usize);
    }
    Ok(v)
}

fn strs<'a>(blob: &'a [u8], off: &[usize]) -> Result<Vec<&'a str>, Status> {
    off.windows(2).map(|w| std::str::from_utf8(&blob[w[0]..w[1]]).map_err(|_| Status::BadArgument)).collect()
}

/// RUST-4 direct gate: the whole `ownership_exact.validate` for one call (validate.rs). Claims are concatenated:
/// positions (int64, 3 per vertex) with `pos_off` (n_claims + 1 element offsets), triangles (int64 vertex indices local
/// to the claim, 3 per triangle) with `tri_off`; strings are UTF-8 in `cstr` (owner_i, class_i interleaved; 2n + 1
/// byte offsets) and `xstr` (over, under, relation per crossing; 3 n_x + 1 offsets); `xclear` int64 clearances (mm).
/// On OK, `*out_ptr`/`*out_len` receive a library-owned buffer with the report bytes (free it with o3e_buffer_free).
/// On any other status there is no buffer: once the argument spans and aliasing are validated the two outputs are set
/// to null/0 before anything else; a BAD_SHAPE/BAD_ARGUMENT detected before that point leaves them UNTOUCHED, so the
/// caller must initialise them (native_bridge passes c_void_p() = null and c_size_t() = 0) (R-RUST4 nit). `counters` (6 u64): informational work counters (validate::Counters).
/// Status: OUT_OF_EXTENT = frame origin outside |o| < 2^62 (the reference raises ValueError), OUT_OF_DOMAIN = frame
/// matrix outside |M| <= 2^12, BAD_ARGUMENT = invalid policy / invalid UTF-8 / an input on which the reference raises.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn o3e_gate_validate(origin: *const i64, origin_len: usize, basis: *const f64, basis_len: usize,
                                           policy: *const i64, policy_len: usize, n_claims: usize, pos: *const i64,
                                           pos_len: usize, pos_off: *const u64, pos_off_len: usize, tri: *const i64,
                                           tri_len: usize, tri_off: *const u64, tri_off_len: usize, cstr: *const u8,
                                           cstr_len: usize, cstr_off: *const u64, cstr_off_len: usize, n_x: usize,
                                           xstr: *const u8, xstr_len: usize, xstr_off: *const u64,
                                           xstr_off_len: usize, xclear: *const i64, xclear_len: usize, nthreads: u32,
                                           counters: *mut u64, counters_len: usize, out_ptr: *mut *mut u8,
                                           out_len: *mut usize) -> i32 {
    guard(|| {
        let (n1, c2, x3) = (n_claims.checked_add(1).ok_or(Status::BadShape)?,
                            mul(2, n_claims)?.checked_add(1).ok_or(Status::BadShape)?,
                            mul(3, n_x)?.checked_add(1).ok_or(Status::BadShape)?);
        no_alias(&[sized(counters as *const u64, counters_len, validate::N_COUNTERS)?,
                   span(out_ptr as *const *mut u8, 1)?, span(out_len as *const usize, 1)?],
                 &[sized(origin, origin_len, 3)?, sized(basis, basis_len, 9)?,
                   sized(policy, policy_len, VALIDATE_POLICY_LEN)?, span(pos, pos_len)?, sized(pos_off, pos_off_len, n1)?,
                   span(tri, tri_len)?, sized(tri_off, tri_off_len, n1)?, span(cstr, cstr_len)?,
                   sized(cstr_off, cstr_off_len, c2)?, span(xstr, xstr_len)?, sized(xstr_off, xstr_off_len, x3)?,
                   sized(xclear, xclear_len, n_x)?])?;
        let (op, ol) = (one(out_ptr)?, one(out_len)?);
        *op = std::ptr::null_mut();
        *ol = 0;
        let o = sl(origin, 3)?;
        let b: [f64; 9] = sl(basis, 9)?.try_into().unwrap();
        let p = sl(policy, VALIDATE_POLICY_LEN)?;
        if !(p[5] == 0 || p[5] == 1) {
            return Err(Status::BadArgument);
        }
        let pol = validate::PolicyIn { coincide_mm: p[0], theta: (p[1], p[2]), alpha: (p[3], p[4]), b2b_error: p[5] == 1 };
        let (posv, triv) = (sl(pos, pos_len)?, sl(tri, tri_len)?);
        let po = offsets(sl(pos_off, n1)?, pos_len, 3)?;
        let to = offsets(sl(tri_off, n1)?, tri_len, 3)?;
        let cs = strs(sl(cstr, cstr_len)?, &offsets(sl(cstr_off, c2)?, cstr_len, 1)?)?;
        let xsv = strs(sl(xstr, xstr_len)?, &offsets(sl(xstr_off, x3)?, xstr_len, 1)?)?;
        let xc = sl(xclear, n_x)?;
        let claims: Vec<validate::ClaimIn> = (0..n_claims).map(|i| validate::ClaimIn {
            owner: cs[2 * i], class: cs[2 * i + 1], pos: &posv[po[i]..po[i + 1]], tris: &triv[to[i]..to[i + 1]] }).collect();
        let xs: Vec<validate::CrossIn> = (0..n_x).map(|i| validate::CrossIn {
            over: xsv[3 * i], under: xsv[3 * i + 1], relation: xsv[3 * i + 2], clearance_mm: xc[i] }).collect();
        let mut cnt = validate::Counters::default();
        let rep = validate::validate([o[0], o[1], o[2]], &b, &pol, &claims, &xs, nthreads as usize, &mut cnt)?;
        sl_mut(counters, validate::N_COUNTERS)?.copy_from_slice(&cnt.to_array());
        let bx = rep.into_boxed_slice();
        *ol = bx.len();
        *op = Box::into_raw(bx) as *mut u8;
        Ok(())
    })
}

/// Free a buffer returned by o3e_gate_validate (exactly the pointer and length it returned; null is a no-op).
#[no_mangle]
pub unsafe extern "C" fn o3e_buffer_free(p: *mut u8, len: usize) {
    if !p.is_null() {
        drop(Box::from_raw(std::ptr::slice_from_raw_parts_mut(p, len)));
    }
}

/// The reference this library's direct gate reproduces: "sha256:<hex>" of compiler/ownership_exact.py (71 bytes).
#[no_mangle]
pub unsafe extern "C" fn o3e_gate_reference(out: *mut u8, out_len: usize) -> i32 {
    guard(|| {
        sized(out as *const u8, out_len, DIGEST_LEN)?;
        put_digest(out, validate::REFERENCE_SHA256)
    })
}
