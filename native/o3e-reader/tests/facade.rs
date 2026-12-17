//! Small, data-independent controls for the default native test run.
use o3e_reader::{
    digest::sha256,
    error::Code,
    facade::{records, shell},
    tables::Tables,
    value::{present, truthy, Value},
};

#[test]
fn wire_order_is_distinct_from_canonical_sort_order() {
    // Two keys in one shape, with an own null and an empty list.
    let b = [
        7, 1, 3, 3, 2, 1, 1, 3, 1, 1, 4, 0, 0, 5, 3, 3, 6, 2, 4, 7, 0, 0, 8, 0, 6, 0, 0, 2, 0, 1,
        1, 1, b'z', b'a',
    ];
    let doc = records::decode(&b).unwrap();
    let order: Vec<&str> = doc.dict().unwrap().iter().map(|(k, _)| &**k).collect();
    assert_eq!(order, ["z", "a"]);
    assert!(matches!(
        doc.get_or("z", &Value::Bool(true)),
        Ok(Value::Null)
    ));
    assert!(present(doc.get("a").unwrap()));
    assert!(!truthy(doc.get("a").unwrap()));
    assert!(!present(doc.get("missing").unwrap()));
    for end in 0..b.len() {
        assert!(records::decode(&b[..end]).is_err());
    }
}

#[test]
fn no_implicit_success_or_reuse() {
    assert_eq!(records::decode(&[0]).unwrap_err().code, Code::RecordStream);
    assert!(matches!(shell::decode(&[0], &[]), Err(e) if e.code == Code::ShellCounts));
    let raw = br#"{
        "kind":"o3e-facade-tables@1","style_version":"o3e-facade@1",
        "cells":{},"wall_repeat":{},"oriel_wall_repeat":{},"stone_boxes":[],
        "const":{"MAT_DETAIL":"d","MAT_ROOF":"r","LIB_PREFIX":"l","WALL_PREFIX":"w",
            "ROOF_REPEAT":1,"MATCH_COS":1,"PLANE_TOL":1,"BAND_MULLION_W":1,
            "ORIEL_CAP":[1,2],"ORIEL_REVEAL":1,"OPENINGS":[]}
    }"#;
    let mut state = Tables::default();
    let pin = sha256(raw);
    for (b, expected, code) in [
        (&b"{}"[..], pin, Code::TablesSha),
        (&b"{}"[..], sha256(b"{}"), Code::TablesParse),
    ] {
        state.load(raw, &pin).unwrap();
        assert!(state.get().is_some());
        assert_eq!(state.load(b, &expected).unwrap_err().code, code);
        assert!(state.get().is_none());
    }
}
