//! RUST-2 cross-platform check: replays gate pair vectors (produced from the Python gate by tools/native/make_gatevec.py)
//! through the native filter+exact kernels. Binary little-endian: "GV1\0", u64 n, i64 t_v, i64 num, i64 den, u64 m;
//! then A (n*9 i64), B (n*9 i64), expected class (n i8, padded to 8), then steep A (m*9), B (m*9), expected (m*3 i8).
use o3e_core::gate;
use std::io::Read;

fn main() {
    let path = std::env::args().nth(1).expect("vector file");
    let mut b = Vec::new();
    std::fs::File::open(path).unwrap().read_to_end(&mut b).unwrap();
    assert_eq!(&b[..4], b"GV1\0");
    let u = |o: usize| u64::from_le_bytes(b[o..o + 8].try_into().unwrap());
    let (n, t_v, num, den, m) = (u(4) as usize, u(12) as i64, u(20) as i64, u(28) as i64, u(36) as usize);
    let mut o = 44;
    let mut take_i64 = |cnt: usize| {
        let v: Vec<i64> = (0..cnt).map(|i| i64::from_le_bytes(b[o + 8 * i..o + 8 * i + 8].try_into().unwrap())).collect();
        o += 8 * cnt;
        v
    };
    let (a, bb) = (take_i64(n * 9), take_i64(n * 9));
    let exp: Vec<i8> = b[o..o + n].iter().map(|&x| x as i8).collect();
    o += (n + 7) / 8 * 8;
    let mut take2 = |cnt: usize| {
        let v: Vec<i64> = (0..cnt).map(|i| i64::from_le_bytes(b[o + 8 * i..o + 8 * i + 8].try_into().unwrap())).collect();
        o += 8 * cnt;
        v
    };
    let (sa, sb) = (take2(m * 9), take2(m * 9));
    let sexp: Vec<i8> = b[o..o + 3 * m].iter().map(|&x| x as i8).collect();
    let mut out = vec![0i8; n];
    let st = gate::classify_arrays(&a, &bb, n, t_v, 1, &mut out).unwrap();
    let bad = out.iter().zip(&exp).filter(|(x, y)| x != y).count();
    let mut sout = vec![0i8; 3 * m];
    let st2 = gate::steep_arrays(&sa, &sb, m, num, den, 1, &mut sout).unwrap();
    let sbad = sout.iter().zip(&sexp).filter(|(x, y)| x != y).count();
    let mut h = 0xcbf29ce484222325u64; // FNV-1a over all outputs (identical across platforms)
    for &x in out.iter().chain(sout.iter()) {
        h = (h ^ (x as u8 as u64)).wrapping_mul(0x100000001b3);
    }
    println!("pairs {} mismatches {} | steep {} mismatches {} | height_exact {} steep_exact {} | outputs_fnv {:016x} | {}",
             n, bad, m, sbad, st.height_exact, st2.steep_exact, h, if bad + sbad == 0 { "PASS" } else { "FAIL" });
    if bad + sbad != 0 {
        std::process::exit(1);
    }
}
