//! Single caller per worker. Host memory must remain valid for each call.
//! Error record is LE code u16, tag[4], zero u16, offset u32 (12 bytes).
use crate::{
    container,
    error::{Code, Error, Result},
    fmath,
};
use std::{
    alloc::{alloc_zeroed, dealloc, Layout},
    cell::Cell,
    ptr, slice,
};

thread_local! {static LAST:Cell<Option<Error>>=const{Cell::new(None)};}
fn guard<T>(failure: T, f: impl FnOnce() -> Result<T> + std::panic::UnwindSafe) -> T {
    match std::panic::catch_unwind(f).unwrap_or_else(|_| Err(Code::Panic.at(0))) {
        Ok(value) => value,
        Err(e) => {
            LAST.set(Some(e));
            failure
        }
    }
}
#[no_mangle]
pub extern "C" fn o3e_abi_version() -> u32 {
    1
}

fn layout(len: u32) -> Result<Layout> {
    if len == 0 || len as usize > container::MAX_OBJECT {
        return Err(Code::Allocation.at(0));
    }
    Layout::from_size_align(len as usize, 8).map_err(|_| Code::Allocation.at(0))
}
#[no_mangle]
pub extern "C" fn o3e_alloc(len: u32) -> *mut u8 {
    guard(ptr::null_mut(), || {
        // SAFETY: layout refuses zero and excessive lengths.
        let p = unsafe { alloc_zeroed(layout(len)?) };
        if p.is_null() {
            Err(Code::Allocation.at(0))
        } else {
            Ok(p)
        }
    })
}
/// # Safety
/// Pass null or a live o3e_alloc pointer and its original length exactly once.
#[no_mangle]
pub unsafe extern "C" fn o3e_free(p: *mut u8, len: u32) {
    guard((), || {
        if !p.is_null() {
            unsafe { dealloc(p, layout(len)?) }
        }
        Ok(())
    })
}
/// # Safety
/// out is null or writable for 12 bytes.
#[no_mangle]
pub unsafe extern "C" fn o3e_last_error(out: *mut u8) -> i32 {
    let Some(e) = LAST.get() else { return 0 };
    if !out.is_null() {
        let mut rec = [0u8; 12];
        rec[..2].copy_from_slice(&(e.code as u16).to_le_bytes());
        rec[2..6].copy_from_slice(&e.chunk);
        rec[8..].copy_from_slice(&e.offset.to_le_bytes());
        unsafe { ptr::write(out.cast::<[u8; 12]>(), rec) };
    }
    e.code as i32
}
/// # Safety
/// Inputs are readable for len and 32 bytes respectively. out is a disjoint
/// writable 68-byte fingerprint buffer. All pointers are borrowed for this call.
#[no_mangle]
pub unsafe extern "C" fn o3e_container_check(
    p: *const u8,
    len: u32,
    root: *const u8,
    out: *mut u8,
) -> i32 {
    let ok = guard(false, || {
        if len as usize > container::MAX_OBJECT {
            return Err(Code::Length.at(24));
        }
        if p.is_null() || root.is_null() || out.is_null() {
            return Err(Code::Argument.at(0));
        }
        let bytes = unsafe { slice::from_raw_parts(p, len as usize) };
        let expected = unsafe { &*root.cast::<[u8; 32]>() };
        let record = container::fingerprint(bytes, expected)?;
        unsafe { ptr::write(out.cast::<[u8; 68]>(), record) };
        Ok(true)
    });
    if ok {
        0
    } else {
        unsafe { o3e_last_error(ptr::null_mut()) }
    }
}
/// # Safety
/// out must be writable for 32 bytes.
#[no_mangle]
pub unsafe extern "C" fn o3e_smoke(out: *mut u8) -> i32 {
    let ok = guard(false, || {
        if out.is_null() {
            return Err(Code::Argument.at(0));
        }
        unsafe { ptr::write(out.cast::<[u8; 32]>(), fmath::smoke()) };
        Ok(true)
    });
    if ok {
        0
    } else {
        unsafe { o3e_last_error(ptr::null_mut()) }
    }
}
#[no_mangle]
pub extern "C" fn o3e_sin(x: f64) -> f64 {
    fmath::sin(x)
}
#[no_mangle]
pub extern "C" fn o3e_cos(x: f64) -> f64 {
    fmath::cos(x)
}
#[no_mangle]
pub extern "C" fn o3e_atan2(y: f64, x: f64) -> f64 {
    fmath::atan2(y, x)
}
#[no_mangle]
pub extern "C" fn o3e_hypot(x: f64, y: f64) -> f64 {
    fmath::hypot(x, y)
}

#[cfg(all(test, not(target_arch = "wasm32")))]
#[test]
fn native_panic_is_contained() {
    assert!(!guard(false, || panic!("injected")));
    assert_eq!(unsafe { o3e_last_error(ptr::null_mut()) }, 900);
    assert!(guard(false, || Ok(true)));
}

/// Diagnostic only. Negative error code or byte length. Null output benchmarks decode + pack.
/// # Safety
/// Input is readable for len bytes, non-null output is disjoint and writable for cap bytes.
#[cfg(feature = "harness")]
#[no_mangle]
pub unsafe extern "C" fn o3e_geo_dump(p: *const u8, len: u32, out: *mut u8, cap: u32) -> i32 {
    guard(None, || {
        if p.is_null() || len as usize > container::MAX_OBJECT {
            return Err(Code::Argument.at(0));
        }
        let input = unsafe { slice::from_raw_parts(p, len as usize) };
        let bytes = crate::geo_harness::run(input, !out.is_null())?;
        if !out.is_null() {
            if bytes.len() > cap as usize {
                return Err(Code::Allocation.at(0));
            }
            unsafe { ptr::copy_nonoverlapping(bytes.as_ptr(), out, bytes.len()) };
        }
        Ok(Some(bytes.len() as i32))
    })
    .unwrap_or_else(|| unsafe { o3e_last_error(ptr::null_mut()) }.saturating_neg())
}
