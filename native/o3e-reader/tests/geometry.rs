use o3e_reader::{geo2, hgrd, names, pack};

const RECENT: &[u8] = include_bytes!("fixtures/recent.geo2");

#[test]
fn far_reference_moves_existing_slot() {
    // 0,0,0,34,3,1 moves id 1 to the front of [2,1,0]. A duplicate
    // entry would leave id 1 instead of id 0 in the third slot.
    let g = geo2::decode(RECENT).unwrap();
    assert_eq!(g.meshes[0].t, [[0, 1, 2], [1, 0, 0]]);
}

#[test]
fn divide_before_narrowing_uv() {
    let g = geo2::decode(RECENT).unwrap();
    let m = &g.meshes[0];
    assert_eq!(m.uv.as_ref().unwrap()[0][0], 16_777_217.);
    assert_eq!(g.uv_units, 10_000);
    let gpu = pack::geometry(m, g.q_um, g.uv_units).unwrap();
    assert_eq!(f64::from(gpu.uv.unwrap()[0][0]), 1677.7216796875);
}

#[test]
fn strip_leading_bom_in_both_name_tables() {
    let names = names::decode(include_bytes!("fixtures/bom.gmat")).unwrap();
    assert_eq!(names, ["soil"]);
    let grid = hgrd::decode(include_bytes!("fixtures/bom.hgrd")).unwrap();
    assert_eq!(grid[0].0, "soil");
}
