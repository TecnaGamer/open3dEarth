//! Fixed synthetic tile only. No allocator or host imports on wasm.
#![cfg_attr(target_arch = "wasm32", no_std)]

#[cfg(target_arch = "wasm32")]
#[panic_handler]
fn panic(_: &core::panic::PanicInfo) -> ! {
    core::arch::wasm32::unreachable()
}

const V: usize = 8600 * 20;
const WIDTH: usize = 800;
const INPUT: usize = V * 8 * 8;
static mut ARENA: [u64; (INPUT + V * 16) / 8] = [0; (INPUT + V * 16) / 8];

#[no_mangle]
pub extern "C" fn arena() -> *mut u8 {
    core::ptr::addr_of_mut!(ARENA).cast()
}

#[no_mangle]
pub extern "C" fn output() -> *mut u8 {
    arena().wrapping_add(INPUT)
}

/// # Safety
/// One caller at a time. Host must first populate arena with the matching
/// bounded fixture and must not access the arena during this call.
#[no_mangle]
pub unsafe extern "C" fn run(k: u32, bytes: usize) {
    use core::slice::{from_raw_parts, from_raw_parts_mut};
    assert!(bytes <= INPUT);
    let out = from_raw_parts_mut(output().cast::<u32>(), V * 4);
    match k {
        1 => decode(from_raw_parts(arena(), bytes), out),
        2 => pack(from_raw_parts(arena().cast(), bytes / 8), out),
        3 => emit(from_raw_parts(arena().cast(), bytes / 4), out),
        _ => panic!(),
    }
}

fn decode(a: &[u8], out: &mut [u32]) {
    let mut pos = 0;
    let mut row = 0i32;
    for i in 0..out.len() {
        let (mut z, mut s) = (0u32, 0);
        loop {
            let b = a[pos];
            pos += 1;
            z |= ((b & 127) as u32) << s;
            if b < 128 {
                break;
            }
            s += 7;
        }
        if i % WIDTH == 0 {
            row = 0
        }
        row += ((z >> 1) as i32) ^ -((z & 1) as i32);
        out[i] = (row + if i < WIDTH { 0 } else { out[i - WIDTH] as i32 }) as u32;
    }
}

// Only positive normal UVs in [0.125,4). Add a half ULP minus one
// plus the retained low bit for round-to-nearest-even.
fn half(x: f64) -> u32 {
    let b = x.to_bits();
    (((b + ((1 << 41) - 1) + ((b >> 42) & 1)) >> 42) - ((1023 - 15) << 10)) as u32
}

#[inline(always)]
fn vertex(o: &mut [u32], x: i32, y: i32, z: i32, mat: i32, n: u32, uv: u32) {
    let xy = x as u32 | (y as u32) << 16;
    let zm = z as u32 | (mat as u32) << 16;
    #[cfg(target_feature = "simd128")]
    {
        use core::arch::wasm32::{u32x4, v128_store};
        assert!(o.len() >= 4);
        unsafe { v128_store(o.as_mut_ptr().cast(), u32x4(xy, zm, n, uv)) };
    }
    #[cfg(not(target_feature = "simd128"))]
    o[..4].copy_from_slice(&[xy, zm, n, uv]);
}

fn normal(x: i32, y: i32, z: i32) -> u32 {
    (x & 255) as u32 | ((y & 255) as u32) << 8 | ((z & 255) as u32) << 16
}

fn pack(a: &[f64], out: &mut [u32]) {
    // Offset makes truncation equivalent to floor on the normal domain.
    let sn = |v: f64| (v * 127.0 + 128.5) as i32 - 128;
    for (p, o) in a.chunks_exact(8).zip(out.chunks_exact_mut(4)) {
        vertex(
            o,
            (p[0] + 0.5) as i32,
            (p[1] + 0.5) as i32,
            (p[2] + 0.5) as i32,
            0,
            normal(sn(p[3]), sn(p[4]), sn(p[5])),
            half(p[6]) | half(p[7]) << 16,
        );
    }
}

fn emit(a: &[i32], out: &mut [u32]) {
    const FACES: [[u8; 4]; 5] = [
        [4, 5, 7, 6],
        [6, 7, 3, 2],
        [0, 1, 5, 4],
        [0, 4, 6, 2],
        [5, 1, 3, 7],
    ];
    const UV: [u32; 4] = [0, 0x3c00, 0x3c003c00, 0x3c000000];
    let mut dst = out.chunks_exact_mut(4);
    for p in a.chunks_exact(9) {
        let (dx, dy) = (p[6], p[7]);
        let sn = |v: i32| (v as f64 * 25.4 + 128.5) as i32 - 128;
        let (nx, ny) = (sn(dx), sn(dy));
        let normals = [
            normal(ny, -nx, 0),
            normal(0, 0, 127),
            normal(0, 0, -127),
            normal(-nx, -ny, 0),
            normal(nx, ny, 0),
        ];
        for (face, n) in FACES.iter().zip(normals) {
            for (&b, uv) in face.iter().zip(UV) {
                let u = if b & 1 != 0 { p[3] } else { 0 };
                let w = if b & 4 != 0 { p[5] } else { 0 };
                vertex(
                    dst.next().unwrap(),
                    p[0] + dx * u + dy * w,
                    p[1] + dy * u - dx * w,
                    p[2] + if b & 2 != 0 { p[4] * 5 } else { 0 },
                    p[8],
                    n,
                    uv,
                );
            }
        }
    }
}
