use o3e_reader::{
    bytes::Reader,
    container::read,
    digest::{crc32, sha256},
    fmath::*,
};

#[test]
fn bounded_streams() {
    for bad in [
        &[128][..],
        &[128, 0],
        &[255, 255, 255, 255, 255, 255, 255, 16],
        &[128; 9],
    ] {
        assert!(Reader::new(bad).uvar().is_err());
    }
    assert_eq!(
        Reader::new(&[255, 255, 255, 255, 255, 255, 255, 15])
            .uvar()
            .unwrap(),
        (1 << 53) - 1
    );
    let mut r = Reader::new(&[1, 2, 0]);
    assert_eq!(r.svar().unwrap(), -1);
    assert!(r.take(usize::MAX).is_err());
    assert_eq!(r.u16().unwrap(), 2);
    assert!(r.u8().is_err());
}
#[test]
fn js_edges() {
    assert_eq!(js_round(-1.5), -1.);
    assert_eq!(js_round(1.5), 2.);
    assert_eq!(js_round(0.49999999999999994), 0.);
    assert_eq!(js_round(-0.5).to_bits(), (-0f64).to_bits());
    assert_eq!(js_min(0., -0.).to_bits(), (-0f64).to_bits());
    assert_eq!(js_max(-0., 0.).to_bits(), 0);
    assert!(js_max(f64::NAN, 1.).is_nan());
    assert!(compare(f64::NAN, 0.).is_err());
}
#[test]
fn empty_table_is_valid_only_at_container_layer() {
    assert_eq!(crc32(&[b"123", b"456789"]), 0xcbf43926);
    let mut a = [0; 64];
    a[..8].copy_from_slice(b"\x89O3I\r\n\x1a\n");
    a[10] = 2;
    a[24] = 64;
    let mut root = sha256(&[]);
    a[32..].copy_from_slice(&root);
    let crc = crc32(&[&a[..20], &a[24..]]);
    a[20..24].copy_from_slice(&crc.to_le_bytes());
    assert_eq!(read(&a, &root).unwrap().minor, 2);
    root[31] ^= 1;
    assert!(read(&a, &root).is_err());
    for end in 0..64 {
        assert!((100..200).contains(&(read(&a[..end], &root).unwrap_err().code as u16)));
    }
}

#[test]
fn size_limit_precedes_header_parsing() {
    use o3e_reader::{container::MAX_OBJECT, error::Code};
    let bytes = vec![0; MAX_OBJECT + 1];
    assert_eq!(
        read(&bytes[..MAX_OBJECT], &[0; 32]).unwrap_err().code,
        Code::Magic
    );
    assert_eq!(read(&bytes, &[0; 32]).unwrap_err().code, Code::Length);
}

#[test]
fn keyed_transaction_checks_even_ancillary_entries_before_expansion() {
    use o3e_reader::{
        error::Code,
        tables::Tables,
        tile::{Options, Tile},
    };
    for (tag, flags) in [(b"IDS ", 0), (b"XTRA", 0), (b"XTRA", 1)] {
        // A valid directory with just one ancillary entry, incapable of
        // producing output. Its key must still be checked before dispatch.
        let mut bytes = [0u8; 128];
        bytes[..8].copy_from_slice(b"\x89O3I\r\n\x1a\n");
        bytes[16] = 1;
        bytes[24] = 128;
        bytes[64..68].copy_from_slice(tag);
        bytes[68] = flags;
        bytes[72] = 2;
        bytes[76..80].copy_from_slice(&(-1i32).to_le_bytes());
        bytes[80..84].copy_from_slice(&3i32.to_le_bytes());
        bytes[112..].copy_from_slice(&sha256(&[])[..16]);
        let root = sha256(&bytes[64..]);
        bytes[32..64].copy_from_slice(&root);
        bytes[88] = 128;
        let crc = crc32(&[&bytes[..20], &bytes[24..]]);
        bytes[20..24].copy_from_slice(&crc.to_le_bytes());

        let code = |level, xy: Option<(i32, i32)>| {
            let opts = Options {
                level,
                layout: 0,
                limit: 524288,
                no_fac: false,
                max_groups: 0,
                origin: None,
            };
            let tables = Tables::default();
            match xy {
                Some(key) => Tile::read_at(&bytes, &root, opts, &tables, key),
                None => Tile::read(&bytes, &root, opts, &tables),
            }
            .err()
            .unwrap()
            .code
        };
        let expected = if flags == 1 {
            Code::Critical
        } else {
            Code::Empty
        };
        assert_eq!(code(2, None), expected);
        assert_eq!(code(2, Some((-1, 3))), expected);
        if flags == 0 {
            assert_eq!(code(2, Some((1, 3))), Code::ChunkKey);
            assert_eq!(code(2, Some((-1, -3))), Code::ChunkKey);
            assert_eq!(code(1, Some((-1, 3))), Code::ChunkKey);
        }
    }
}
