//! Identity digests, ported from compiler/identity.py (the reference; the ledger state machine stays in Python).
//!
//! Ported here: the authority syntax, the fid format, the genesis head and the hash chain (head_i = digest_obj(event_i),
//! each event carrying seq = i and prev = head_{i-1}). Semantic validation of events (CREATE/SPLIT/... rules) is NOT
//! ported: `ledger_chain` verifies only the chain, the final head and the record envelope.

use crate::canon::{digest_obj, parse, Value};
use crate::Status;

pub const LEDGER_SCHEMA: &str = "o3e.identity_ledger";
pub const SERIAL_WIDTH: usize = 10;

/// AUTHORITY_RE = ^[a-z0-9][a-z0-9.]*(-[a-z0-9.]+)*$ and len <= 64, matched over the WHOLE string.
/// NOTE (finding): Python's re.match with `$` also accepts ONE trailing "\n"; this port does not (strict).
pub fn authority_valid(a: &str) -> bool {
    let b = a.as_bytes();
    if b.is_empty() || a.chars().count() > 64 {
        return false;
    }
    let body = |c: u8| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'.';
    if !(b[0].is_ascii_lowercase() || b[0].is_ascii_digit()) {
        return false;
    }
    // after the first char: groups of [a-z0-9.]* separated by single '-' each followed by >= 1 body char
    let mut prev_dash = false;
    for &c in &b[1..] {
        if c == b'-' {
            if prev_dash {
                return false;
            }
            prev_dash = true;
        } else if body(c) {
            prev_dash = false;
        } else {
            return false;
        }
    }
    !prev_dash
}

/// f"f-{authority}-{serial:010d}" (Python pads the sign inside the width, as Rust's {:010} does).
pub fn format_fid(authority: &str, serial: i64) -> String {
    format!("f-{authority}-{serial:0width$}", width = SERIAL_WIDTH)
}

/// digest_obj(["o3e.identity_ledger.genesis", authority])
pub fn genesis_head(authority: &str) -> String {
    digest_obj(&Value::List(vec![Value::str("o3e.identity_ledger.genesis"), Value::str(authority)]))
}

/// Verify the hash chain of a ledger record (canonical or not) and return every head (heads[0] = genesis).
pub fn ledger_chain(record_json: &[u8]) -> Result<Vec<String>, Status> {
    let rec = parse(record_json)?;
    if rec.get("schema").and_then(Value::as_str) != Some(LEDGER_SCHEMA)
        || rec.get("schema_version") != Some(&Value::int(1))
    {
        return Err(Status::BadArgument);
    }
    let auth = rec.get("authority").and_then(Value::as_str).ok_or(Status::BadArgument)?;
    if !authority_valid(auth) {
        return Err(Status::BadArgument);
    }
    let evs = match rec.get("events") {
        Some(Value::List(xs)) => xs,
        _ => return Err(Status::BadArgument),
    };
    let mut heads = vec![genesis_head(auth)];
    for (i, ev) in evs.iter().enumerate() {
        let seq_ok = ev.get("seq") == Some(&Value::Int(i.to_string()));
        let prev_ok = ev.get("prev").and_then(Value::as_str) == Some(heads[i].as_str());
        if !matches!(ev, Value::Map(_)) || !seq_ok || !prev_ok {
            return Err(Status::ChainBroken);
        }
        heads.push(digest_obj(ev));
    }
    if rec.get("head").and_then(Value::as_str) != Some(heads[heads.len() - 1].as_str()) {
        return Err(Status::ChainBroken);
    }
    Ok(heads)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn authority_syntax() {
        for ok in ["o3e-default", "a", "0", "a.b-c.d", "a..-b", "x-y-z"] {
            assert!(authority_valid(ok), "{ok}");
        }
        for bad in ["", "-a", "A", "a-", "a--b", ".a", "a_b", "a\n", "\u{e9}"] {
            assert!(!authority_valid(bad), "{bad:?}");
        }
        assert!(!authority_valid(&"a".repeat(65)));
    }

    #[test]
    fn fid_format() {
        assert_eq!(format_fid("o3e-default", 7), "f-o3e-default-0000000007");
        assert_eq!(format_fid("x", -1), "f-x--000000001");
        assert_eq!(format_fid("x", 12345678901), "f-x-12345678901");
    }
}
