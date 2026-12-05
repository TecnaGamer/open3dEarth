//! RUST-X cross-platform determinism check: reads a tab-separated vector file (op, input, expected) whose `expected`
//! column was produced by the PYTHON reference (tools/native/make_xvec.py), recomputes every line with o3e-core and
//! compares byte for byte (value AND accept/reject decision). Floats travel as 16-hex-digit IEEE bit patterns.
//! Usage: cargo run --release --example xvec -- <vectors.tsv>      exit 0 = all equal.
use o3e_core::canon::{array_digest, canonicalize, digest_bytes, hex};
use o3e_core::coords::{dequantize_ecef, frame_matrix, mm_to_v, quantize_ecef, quantize_ecef_int, Frame};
use o3e_core::identity::{authority_valid, format_fid, genesis_head, ledger_chain};
use o3e_core::predicates as pr;
use o3e_core::Status;
use std::collections::BTreeMap;

fn err(s: Status) -> String {
    let n = match s {
        Status::NonFinite => "NON_FINITE",
        Status::NotRepresentable => "NOT_REPRESENTABLE",
        Status::OutOfDomain => "OUT_OF_DOMAIN",
        Status::OutOfExtent => "OUT_OF_EXTENT",
        _ => return format!("ERR:{:?}", s),
    };
    format!("ERR:{n}")
}
fn fh(f: f64) -> String {
    format!("{:016x}", f.to_bits())
}
fn pf(s: &str) -> f64 {
    f64::from_bits(u64::from_str_radix(s, 16).expect("hex f64"))
}
fn pi(s: &str) -> i64 {
    s.parse().expect("int")
}
fn unhex(s: &str) -> Vec<u8> {
    (0..s.len() / 2).map(|i| u8::from_str_radix(&s[2 * i..2 * i + 2], 16).unwrap()).collect()
}
fn ints(v: &[i64]) -> String {
    v.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(" ")
}
fn signs<I: IntoIterator<Item = pr::W>>(it: I) -> String {
    it.into_iter().map(|w| match w.sign() { -1 => '-', 0 => '0', _ => '+' }).collect()
}

fn frame(t: &[&str]) -> Result<Frame, Status> {
    let mut b = [0f64; 9];
    for i in 0..9 {
        b[i] = pf(t[3 + i]);
    }
    Frame::new([pi(t[0]), pi(t[1]), pi(t[2])], b, pi(t[12]))
}

fn compute(op: &str, input: &str) -> String {
    let t: Vec<&str> = input.split(' ').collect();
    match op {
        "Q" => {
            let x: Vec<f64> = t.iter().map(|s| pf(s)).collect();
            let mut o = [0i64; 3];
            match quantize_ecef(&x, &mut o) { Ok(()) => format!("OK {}", ints(&o)), Err(e) => err(e) }
        }
        "QI" => {
            let x: Vec<i64> = t.iter().map(|s| pi(s)).collect();
            let mut o = [0i64; 3];
            match quantize_ecef_int(&x, &mut o) { Ok(()) => format!("OK {}", ints(&o)), Err(e) => err(e) }
        }
        "DQ" => {
            let k: Vec<i64> = t.iter().map(|s| pi(s)).collect();
            let mut o = [0f64; 3];
            match dequantize_ecef(&k, &mut o) {
                Ok(()) => format!("OK {}", o.iter().map(|v| fh(*v)).collect::<Vec<_>>().join(" ")),
                Err(e) => err(e),
            }
        }
        "L2E" => match frame(&t) {
            Err(e) => err(e),
            Ok(f) => {
                let x: Vec<f64> = t[13..16].iter().map(|s| pf(s)).collect();
                let mut o = [0i64; 3];
                match f.local_to_ecef_q(&x, &mut o) { Ok(()) => format!("OK {}", ints(&o)), Err(e) => err(e) }
            }
        },
        "E2L" => match frame(&t) {
            Err(e) => err(e),
            Ok(f) => {
                let k: Vec<i64> = t[13..16].iter().map(|s| pi(s)).collect();
                let mut o = [0f64; 3];
                match f.ecef_q_to_local(&k, &mut o) {
                    Ok(()) => format!("OK {}", o.iter().map(|v| fh(*v)).collect::<Vec<_>>().join(" ")),
                    Err(e) => err(e),
                }
            }
        },
        "FM" => {
            let mut b = [0f64; 9];
            for i in 0..9 { b[i] = pf(t[i]); }
            match frame_matrix(&b) { Ok(m) => format!("OK {}", ints(&m)), Err(e) => err(e) }
        }
        "MM" => mm_to_v(pi(t[0])).to_string(),
        "CANON" => match canonicalize(&unhex(t[0])) {
            Ok(b) => format!("OK {} {}", hex(&b), digest_bytes(&b)),
            Err(_) => "ERR".into(),
        },
        "ARR" => {
            let kind = t[0].as_bytes()[0];
            let shape: Vec<u64> = if t[2] == "-" { vec![] } else { t[2].split(',').map(|s| s.parse().unwrap()).collect() };
            let data = if t.len() > 3 { unhex(t[3]) } else { vec![] };
            match array_digest(kind, t[1].parse().unwrap(), &shape, &data) { Ok(d) => d, Err(_) => "ERR".into() }
        }
        "AUTH" => {
            let a = if t[0] == "-" { String::new() } else { String::from_utf8(unhex(t[0])).unwrap() };
            if !authority_valid(&a) { return "ERR".into(); }
            format!("OK {} {}", genesis_head(&a), format_fid(&a, pi(t[1])))
        }
        "LEDGER" => match ledger_chain(&unhex(t[0])) { Ok(h) => format!("OK {}", h.join(" ")), Err(_) => "ERR".into() },
        "PRED" => {
            let v: Vec<i64> = t[..18].iter().map(|s| pi(s)).collect();
            let tv = pi(t[18]);
            let (a, b) = (pr::tri_at(&v, 0), pr::tri_at(&v, 1));
            let (ca, oka) = pr::ccw(&a);
            let (cb, okb) = pr::ccw(&b);
            let cls: i8 = if oka && okb { pr::classify(&ca, &cb, tv) } else { -1 };
            format!(
                "nz={} or={} orients={} heights={} cls={}",
                signs(pr::expr_nonzero(&a)),
                signs([pr::orient(&a[0], &a[1], &a[2])]),
                signs(pr::expr_orients(&a, &b)),
                signs(pr::expr_heights(&a, &b, tv)),
                cls
            )
        }
        _ => format!("UNKNOWN_OP {op}"),
    }
}

fn main() {
    let path = std::env::args().nth(1).expect("usage: xvec <vectors.tsv>");
    let text = std::fs::read_to_string(&path).expect("read vectors");
    let mut per_op: BTreeMap<String, (u64, u64)> = BTreeMap::new();
    let mut first_bad: Option<String> = None;
    let mut all = Vec::new();
    let (mut n, mut bad) = (0u64, 0u64);
    for (ln, line) in text.lines().enumerate() {
        if line.is_empty() || line.starts_with('#') { continue; }
        let f: Vec<&str> = line.splitn(3, '\t').collect();
        assert!(f.len() == 3, "bad vector line {}", ln + 1);
        let got = compute(f[0], f[1]);
        all.extend_from_slice(got.as_bytes());
        all.push(b'\n');
        let e = per_op.entry(f[0].to_string()).or_insert((0, 0));
        e.0 += 1;
        n += 1;
        if got != f[2] {
            e.1 += 1;
            bad += 1;
            if first_bad.is_none() {
                first_bad = Some(format!("line {} op {} input {:.200}\n  expected {:.300}\n  got      {:.300}", ln + 1, f[0], f[1], f[2], got));
            }
        }
    }
    for (op, (c, b)) in &per_op { println!("{op:8} n={c:7} mismatches={b}"); }
    println!("outputs_digest {}", digest_bytes(&all));
    println!("target {}-{} pointer_width={}", std::env::consts::ARCH, std::env::consts::OS, usize::BITS);
    if let Some(m) = first_bad { println!("FIRST MISMATCH: {m}"); }
    println!("TOTAL n={n} mismatches={bad} {}", if bad == 0 { "PASS" } else { "FAIL" });
    std::process::exit(if bad == 0 { 0 } else { 1 });
}
