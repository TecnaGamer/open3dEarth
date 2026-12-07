//! RUST-3 cross-platform check: replays classify_full and box_pairs vectors produced by the PYTHON gate
//! (tools/native/make_rust3vec.py, format R3V2). Checks against Python: class exact; the exact-reporting flag mask equals
//! the Python-derived mask (an independent check: rows the native kernel hands to the Python exact path are not trusted
//! blindly); lo/hi equal as values on every overlapping unflagged row; stats parity; box pair lists identical.
//! Prints one FNV-1a over all native outputs (identical across platforms). Exit status 0 = PASS, 1 = FAIL,
//! 2 = unreadable/unsupported vector file (R3V1 files carry no flag mask: regenerate).
use o3e_core::{gate, sweep};
use std::io::Read;

struct R<'a> { b: &'a [u8], o: usize }
impl<'a> R<'a> {
    fn u64(&mut self) -> u64 { let v = u64::from_le_bytes(self.b[self.o..self.o + 8].try_into().unwrap()); self.o += 8; v }
    fn i64s(&mut self, n: usize) -> Vec<i64> { let v = (0..n).map(|i| i64::from_le_bytes(self.b[self.o + 8 * i..self.o + 8 * i + 8].try_into().unwrap())).collect(); self.o += 8 * n; v }
    fn f64s(&mut self, n: usize) -> Vec<f64> { let v = (0..n).map(|i| f64::from_le_bytes(self.b[self.o + 8 * i..self.o + 8 * i + 8].try_into().unwrap())).collect(); self.o += 8 * n; v }
}
fn fnv(h: &mut u64, bytes: &[u8]) { for &x in bytes { *h = (*h ^ x as u64).wrapping_mul(0x100000001b3); } }

fn main() {
    let path = std::env::args().nth(1).expect("vector file");
    let mut buf = Vec::new();
    std::fs::File::open(path).unwrap().read_to_end(&mut buf).unwrap();
    if buf.len() < 4 || &buf[..4] != b"R3V2" {
        eprintln!("unsupported vector file (need R3V2; R3V1 has no expected flag mask: regenerate with make_rust3vec.py)");
        std::process::exit(2);
    }
    let mut r = R { b: &buf, o: 4 };
    let (n, t_v, nb) = (r.u64() as usize, r.u64() as i64, r.u64() as usize);
    let (a, b) = (r.i64s(9 * n), r.i64s(9 * n));
    let cexp: Vec<i8> = buf[r.o..r.o + n].iter().map(|&x| x as i8).collect();
    r.o += (n + 7) / 8 * 8;
    let (lexp, hexp) = (r.f64s(n), r.f64s(n));
    let (orient_py, height_py) = (r.u64(), r.u64());
    let mexp: Vec<u8> = buf[r.o..r.o + n].to_vec();
    r.o += (n + 7) / 8 * 8;
    let (mut cls, mut lo, mut hi, mut fl) = (vec![0i8; n], vec![0f64; n], vec![0f64; n], vec![0u8; n]);
    let st = gate::classify_full_arrays(&a, &b, n, t_v, 1, &mut cls, &mut lo, &mut hi, &mut fl).unwrap();
    let mut h = 0xcbf29ce484222325u64;
    let (mut bad_c, mut bad_v, mut bad_m, mut flagged) = (0, 0, 0, 0);
    for i in 0..n {
        if cls[i] != cexp[i] { bad_c += 1; }
        if (fl[i] & 1) != mexp[i] { bad_m += 1; }
        if fl[i] & 1 != 0 { flagged += 1; } else if cls[i] != 0 && !(lo[i] == lexp[i] && hi[i] == hexp[i]) { bad_v += 1; }
    }
    fnv(&mut h, &cls.iter().map(|&x| x as u8).collect::<Vec<_>>());
    for x in lo.iter().chain(hi.iter()) { fnv(&mut h, &x.to_bits().to_le_bytes()); }
    fnv(&mut h, &fl);
    let stat_ok = st.orient_unc == orient_py && st.height_unc == height_py;
    let (mut box_bad, mut box_pairs_total) = (0, 0usize);
    for _ in 0..nb {
        let (m, dim, k) = (r.u64() as usize, r.u64() as usize, r.u64() as usize);
        let (lo_b, hi_b, ow, exp) = (r.f64s(m * dim), r.f64s(m * dim), r.i64s(m), r.i64s(2 * k));
        let got = match sweep::box_pairs(&lo_b, &hi_b, dim, &ow) {
            Ok(g) => g,
            Err(e) => { println!("box set error {:?}", e); box_bad += 1; continue; }
        };
        let flat: Vec<i64> = got.iter().flat_map(|p| [p[0], p[1]]).collect();
        if flat != exp { box_bad += 1; }
        box_pairs_total += got.len();
        for x in &flat { fnv(&mut h, &x.to_le_bytes()); }
    }
    let pass = bad_c == 0 && bad_v == 0 && bad_m == 0 && stat_ok && box_bad == 0 && r.o == buf.len();
    println!("pairs {} class_mismatches {} lohi_mismatches {} flag_mask_mismatches {} lohi_exact_flagged {} stats_parity {} | box_sets {} box_mismatch_sets {} box_pairs {} | height_exact {} outputs_fnv {:016x} | {}",
        n, bad_c, bad_v, bad_m, flagged, stat_ok, nb, box_bad, box_pairs_total, st.height_exact, h,
        if pass { "PASS" } else { "FAIL" });
    std::process::exit(if pass { 0 } else { 1 });
}
