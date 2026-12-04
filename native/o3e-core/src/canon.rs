//! Canonical encoding and digests, ported from compiler/canon.py (the reference).
//!
//! Canonical JSON: UTF-8, keys sorted by code point (== byte order of valid UTF-8), separators "," and ":", no
//! whitespace, values null/bool/int/str/list/map only, floats rejected; string escaping identical to CPython's
//! json encoder with ensure_ascii=False (`\" \\ \b \f \n \r \t`, other U+0000..U+001F as lowercase `\u00xx`,
//! everything else raw, including U+007F and U+2028). Digests are "sha256:<lowercase hex>".
//!
//! Integers are kept as normalized decimal strings, so the integer domain matches CPython's (arbitrary precision,
//! bounded by CPython's default 4300-digit str limit, which both json.loads and json.dumps enforce).
//! The JSON parser is the ingress for stored records (e.g. ledger bytes). It is STRICTER than Python's json.loads on
//! purpose (documented in handoffs/RUST-1-final.md): UTF-8 only (no BOM / UTF-16 / UTF-32 autodetection), lone
//! surrogates rejected at parse time (Python fails later, at UTF-8 encode), nesting depth <= MAX_DEPTH.
//! Duplicate keys: last value wins (same as json.loads).

use crate::Status;
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;

pub const MAX_INT_DIGITS: usize = 4300;
pub const MAX_DEPTH: usize = 256;

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Value {
    Null,
    Bool(bool),
    /// normalized decimal: optional '-', no leading zeros, never "-0"
    Int(String),
    Str(String),
    List(Vec<Value>),
    Map(BTreeMap<String, Value>),
}

impl Value {
    pub fn int(v: i64) -> Value {
        Value::Int(v.to_string())
    }
    pub fn str(s: &str) -> Value {
        Value::Str(s.to_owned())
    }
    pub fn get(&self, k: &str) -> Option<&Value> {
        match self {
            Value::Map(m) => m.get(k),
            _ => None,
        }
    }
    pub fn as_str(&self) -> Option<&str> {
        match self {
            Value::Str(s) => Some(s),
            _ => None,
        }
    }
}

// ---- encoder ----------------------------------------------------------------------------------------------------
fn encode_str(s: &str, out: &mut Vec<u8>) {
    out.push(b'"');
    for ch in s.chars() {
        match ch {
            '"' => out.extend_from_slice(b"\\\""),
            '\\' => out.extend_from_slice(b"\\\\"),
            '\n' => out.extend_from_slice(b"\\n"),
            '\r' => out.extend_from_slice(b"\\r"),
            '\t' => out.extend_from_slice(b"\\t"),
            '\u{08}' => out.extend_from_slice(b"\\b"),
            '\u{0c}' => out.extend_from_slice(b"\\f"),
            c if (c as u32) < 0x20 => {
                const HEX: &[u8; 16] = b"0123456789abcdef";
                let v = c as u32;
                out.extend_from_slice(b"\\u00");
                out.push(HEX[(v >> 4) as usize]);
                out.push(HEX[(v & 15) as usize]);
            }
            c => {
                let mut buf = [0u8; 4];
                out.extend_from_slice(c.encode_utf8(&mut buf).as_bytes());
            }
        }
    }
    out.push(b'"');
}

pub fn encode_into(v: &Value, out: &mut Vec<u8>) {
    match v {
        Value::Null => out.extend_from_slice(b"null"),
        Value::Bool(true) => out.extend_from_slice(b"true"),
        Value::Bool(false) => out.extend_from_slice(b"false"),
        Value::Int(d) => out.extend_from_slice(d.as_bytes()),
        Value::Str(s) => encode_str(s, out),
        Value::List(xs) => {
            out.push(b'[');
            for (i, x) in xs.iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                encode_into(x, out);
            }
            out.push(b']');
        }
        Value::Map(m) => {
            out.push(b'{');
            for (i, (k, x)) in m.iter().enumerate() {
                if i > 0 {
                    out.push(b',');
                }
                encode_str(k, out);
                out.push(b':');
                encode_into(x, out);
            }
            out.push(b'}');
        }
    }
}

pub fn canonical_bytes(v: &Value) -> Vec<u8> {
    let mut out = Vec::new();
    encode_into(v, &mut out);
    out
}

pub fn sha256(data: &[u8]) -> [u8; 32] {
    Sha256::digest(data).into()
}

pub fn hex(d: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut s = String::with_capacity(d.len() * 2);
    for &b in d {
        s.push(HEX[(b >> 4) as usize] as char);
        s.push(HEX[(b & 15) as usize] as char);
    }
    s
}

/// canon.digest_bytes
pub fn digest_bytes(data: &[u8]) -> String {
    format!("sha256:{}", hex(&sha256(data)))
}

/// canon.digest_obj
pub fn digest_obj(v: &Value) -> String {
    digest_bytes(&canonical_bytes(v))
}

/// canon.array_digest for integer arrays: canonical({"dtype": <numpy dtype.str>, "shape": [...]}) || 0x00 || LE bytes.
/// `kind` is b'i' or b'u', `itemsize` 1/2/4/8; `le_data` must already be little-endian, C order.
pub fn array_digest(kind: u8, itemsize: usize, shape: &[u64], le_data: &[u8]) -> Result<String, Status> {
    if !(kind == b'i' || kind == b'u') || ![1usize, 2, 4, 8].contains(&itemsize) {
        return Err(Status::BadArgument);
    }
    let count = shape.iter().try_fold(1u64, |a, &d| a.checked_mul(d)).ok_or(Status::BadShape)?;
    if count.checked_mul(itemsize as u64) != Some(le_data.len() as u64) {
        return Err(Status::BadShape);
    }
    // numpy dtype.str: byte-order char '|' for single-byte types, '<' after newbyteorder('<') otherwise
    let dtype = format!("{}{}{}", if itemsize == 1 { '|' } else { '<' }, kind as char, itemsize);
    let mut head = BTreeMap::new();
    head.insert("dtype".to_owned(), Value::Str(dtype));
    head.insert("shape".to_owned(), Value::List(shape.iter().map(|d| Value::Int(d.to_string())).collect()));
    // streamed: header || 0x00 || data, without copying the (possibly large) array
    let mut h = Sha256::new();
    h.update(canonical_bytes(&Value::Map(head)));
    h.update([0u8]);
    h.update(le_data);
    let d: [u8; 32] = h.finalize().into();
    Ok(format!("sha256:{}", hex(&d)))
}

/// array_digest of an int64 array given as native i64 (converted to little-endian here).
pub fn array_digest_i64(shape: &[u64], data: &[i64]) -> Result<String, Status> {
    let mut le = Vec::with_capacity(data.len() * 8);
    for v in data {
        le.extend_from_slice(&v.to_le_bytes());
    }
    array_digest(b'i', 8, shape, &le)
}

// ---- strict JSON ingress --------------------------------------------------------------------------------------------
struct Parser<'a> {
    s: &'a [u8],
    i: usize,
}

impl<'a> Parser<'a> {
    fn ws(&mut self) {
        while self.i < self.s.len() && matches!(self.s[self.i], b' ' | b'\t' | b'\n' | b'\r') {
            self.i += 1;
        }
    }
    fn peek(&self) -> Option<u8> {
        self.s.get(self.i).copied()
    }
    fn lit(&mut self, w: &[u8]) -> bool {
        if self.s[self.i..].starts_with(w) {
            self.i += w.len();
            true
        } else {
            false
        }
    }
    fn value(&mut self, depth: usize) -> Result<Value, Status> {
        if depth > MAX_DEPTH {
            return Err(Status::Parse);
        }
        self.ws();
        match self.peek().ok_or(Status::Parse)? {
            b'n' if self.lit(b"null") => Ok(Value::Null),
            b't' if self.lit(b"true") => Ok(Value::Bool(true)),
            b'f' if self.lit(b"false") => Ok(Value::Bool(false)),
            // json.loads yields a float for these: a canonical record rejects floats
            b'N' if self.lit(b"NaN") => Err(Status::NonCanonical),
            b'I' if self.lit(b"Infinity") => Err(Status::NonCanonical),
            b'"' => Ok(Value::Str(self.string()?)),
            b'[' => {
                self.i += 1;
                let mut xs = Vec::new();
                self.ws();
                if self.peek() == Some(b']') {
                    self.i += 1;
                    return Ok(Value::List(xs));
                }
                loop {
                    xs.push(self.value(depth + 1)?);
                    self.ws();
                    match self.peek() {
                        Some(b',') => self.i += 1,
                        Some(b']') => {
                            self.i += 1;
                            return Ok(Value::List(xs));
                        }
                        _ => return Err(Status::Parse),
                    }
                }
            }
            b'{' => {
                self.i += 1;
                let mut m = BTreeMap::new();
                self.ws();
                if self.peek() == Some(b'}') {
                    self.i += 1;
                    return Ok(Value::Map(m));
                }
                loop {
                    self.ws();
                    if self.peek() != Some(b'"') {
                        return Err(Status::Parse);
                    }
                    let k = self.string()?;
                    self.ws();
                    if self.peek() != Some(b':') {
                        return Err(Status::Parse);
                    }
                    self.i += 1;
                    let v = self.value(depth + 1)?;
                    m.insert(k, v); // duplicate key: last wins (json.loads)
                    self.ws();
                    match self.peek() {
                        Some(b',') => self.i += 1,
                        Some(b'}') => {
                            self.i += 1;
                            return Ok(Value::Map(m));
                        }
                        _ => return Err(Status::Parse),
                    }
                }
            }
            b'-' | b'0'..=b'9' => self.number(),
            _ => Err(Status::Parse),
        }
    }
    fn number(&mut self) -> Result<Value, Status> {
        let start = self.i;
        let neg = self.peek() == Some(b'-');
        if neg {
            self.i += 1;
            if self.lit(b"Infinity") {
                return Err(Status::NonCanonical);
            }
        }
        let ds = self.i;
        match self.peek() {
            Some(b'0') => self.i += 1,
            Some(b'1'..=b'9') => {
                while matches!(self.peek(), Some(b'0'..=b'9')) {
                    self.i += 1;
                }
            }
            _ => return Err(Status::Parse),
        }
        let de = self.i;
        let mut is_float = false;
        if self.peek() == Some(b'.') && matches!(self.s.get(self.i + 1), Some(b'0'..=b'9')) {
            is_float = true;
            self.i += 1;
            while matches!(self.peek(), Some(b'0'..=b'9')) {
                self.i += 1;
            }
        }
        if matches!(self.peek(), Some(b'e' | b'E')) {
            let mut j = self.i + 1;
            if matches!(self.s.get(j), Some(b'+' | b'-')) {
                j += 1;
            }
            if matches!(self.s.get(j), Some(b'0'..=b'9')) {
                is_float = true;
                self.i = j;
                while matches!(self.peek(), Some(b'0'..=b'9')) {
                    self.i += 1;
                }
            }
        }
        if is_float {
            return Err(Status::NonCanonical);
        }
        let digits = std::str::from_utf8(&self.s[ds..de]).map_err(|_| Status::Parse)?;
        if digits.len() > MAX_INT_DIGITS {
            return Err(Status::Parse); // CPython int(): "Exceeds the limit (4300 digits)"
        }
        let _ = start;
        Ok(Value::Int(if neg && digits != "0" { format!("-{digits}") } else { digits.to_owned() }))
    }
    fn hex4(&mut self) -> Result<u32, Status> {
        let h = self.s.get(self.i..self.i + 4).ok_or(Status::Parse)?;
        let mut v = 0u32;
        for &c in h {
            v = v * 16 + (c as char).to_digit(16).ok_or(Status::Parse)?;
        }
        self.i += 4;
        Ok(v)
    }
    fn string(&mut self) -> Result<String, Status> {
        self.i += 1; // opening quote
        let mut out = String::new();
        loop {
            let c = self.peek().ok_or(Status::Parse)?;
            match c {
                b'"' => {
                    self.i += 1;
                    return Ok(out);
                }
                b'\\' => {
                    self.i += 1;
                    let e = self.peek().ok_or(Status::Parse)?;
                    self.i += 1;
                    match e {
                        b'"' => out.push('"'),
                        b'\\' => out.push('\\'),
                        b'/' => out.push('/'),
                        b'b' => out.push('\u{08}'),
                        b'f' => out.push('\u{0c}'),
                        b'n' => out.push('\n'),
                        b'r' => out.push('\r'),
                        b't' => out.push('\t'),
                        b'u' => {
                            let u = self.hex4()?;
                            let cp = if (0xD800..0xDC00).contains(&u) {
                                // high surrogate: must be followed by \u low surrogate, else lone (rejected)
                                if self.s.get(self.i..self.i + 2) != Some(b"\\u") {
                                    return Err(Status::NonCanonical);
                                }
                                self.i += 2;
                                let lo = self.hex4()?;
                                if !(0xDC00..0xE000).contains(&lo) {
                                    return Err(Status::NonCanonical);
                                }
                                0x10000 + ((u - 0xD800) << 10) + (lo - 0xDC00)
                            } else if (0xDC00..0xE000).contains(&u) {
                                return Err(Status::NonCanonical);
                            } else {
                                u
                            };
                            out.push(char::from_u32(cp).ok_or(Status::Parse)?);
                        }
                        _ => return Err(Status::Parse),
                    }
                }
                0x00..=0x1f => return Err(Status::Parse), // json.loads(strict=True)
                _ => {
                    // copy one UTF-8 scalar (input was validated as UTF-8 up front)
                    let len = match c {
                        0x00..=0x7f => 1,
                        0xc0..=0xdf => 2,
                        0xe0..=0xef => 3,
                        _ => 4,
                    };
                    let ch = std::str::from_utf8(&self.s[self.i..self.i + len]).map_err(|_| Status::Parse)?;
                    out.push_str(ch);
                    self.i += len;
                }
            }
        }
    }
}

/// Parse one JSON text (UTF-8) into a canonical Value. Floats/NaN/Infinity -> NonCanonical; syntax -> Parse.
pub fn parse(text: &[u8]) -> Result<Value, Status> {
    std::str::from_utf8(text).map_err(|_| Status::Parse)?;
    let mut p = Parser { s: text, i: 0 };
    let v = p.value(0)?;
    p.ws();
    if p.i != text.len() {
        return Err(Status::Parse);
    }
    Ok(v)
}

/// parse + canonical_bytes (the differential-test entry for arbitrary JSON texts).
pub fn canonicalize(text: &[u8]) -> Result<Vec<u8>, Status> {
    Ok(canonical_bytes(&parse(text)?))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn canonical_basics() {
        // \x5c is a backslash: JSON escapes are spelled with it so no tool decodes them in this source
        let b = canonicalize(b" { \"b\" : [1, -0, true, null], \"a\": \"x\x5cu00e9\x5cn\", \"a\": \"y\" } ").unwrap();
        assert_eq!(b, br#"{"a":"y","b":[1,0,true,null]}"#.to_vec());
        let b = canonicalize(b"\"\x5cu00e9\x5cu001f\x5cu007f\x5cud83d\x5cude00\x5c/\"").unwrap();
        assert_eq!(b, "\"\u{e9}\\u001f\u{7f}\u{1f600}/\"".as_bytes());
        assert_eq!(canonicalize(b"1.0"), Err(Status::NonCanonical));
        assert_eq!(canonicalize(b"1e3"), Err(Status::NonCanonical));
        assert_eq!(canonicalize(b"-Infinity"), Err(Status::NonCanonical));
        assert_eq!(canonicalize(br#""\ud800""#), Err(Status::NonCanonical));
        assert_eq!(canonicalize(b"01"), Err(Status::Parse));
        assert_eq!(canonicalize(b"[1,]"), Err(Status::Parse));
        assert_eq!(canonicalize(b"\"a\x01\""), Err(Status::Parse));
    }

    #[test]
    fn digest_of_empty_and_known_vector() {
        assert_eq!(digest_bytes(b""), "sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
        assert_eq!(digest_bytes(b"abc"), "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    }

    #[test]
    fn array_digest_header_layout() {
        // header must be {"dtype":"<i8","shape":[2,3]} followed by 0x00
        let d = array_digest_i64(&[2, 3], &[1, 2, 3, 4, 5, 6]).unwrap();
        let mut buf = br#"{"dtype":"<i8","shape":[2,3]}"#.to_vec();
        buf.push(0);
        for v in 1i64..=6 {
            buf.extend_from_slice(&v.to_le_bytes());
        }
        assert_eq!(d, digest_bytes(&buf));
        assert_eq!(array_digest(b'i', 8, &[2, 3], &[0u8; 40]), Err(Status::BadShape));
    }
}
