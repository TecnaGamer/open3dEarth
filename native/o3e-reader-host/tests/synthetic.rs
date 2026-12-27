//! Library tests on sites of compiler/tests/synthetic_site.py. O3E_SYNTHETIC
//! lists folders with `site` and `truth.json` (check.sh makes them). The truth
//! is what the compiler's writers were given, so no reader code is behind it.
use o3e_reader::{error::Code, tables::parse_manifest, value::Value};
use o3e_reader_host::{
    buildings::{Batch, Building, Part},
    store::Site,
    Error::{self, *},
};
use std::{
    collections::{BTreeMap, BTreeSet},
    env, fs,
    io::Write,
    path::{Path, PathBuf},
    process::Command,
};

type Point = [f64; 3];
type Tri = [Point; 3];

struct Truth {
    name: String,
    cell: (i32, i32),
    foot: Vec<[f64; 2]>,
    numbers: BTreeMap<&'static str, f64>,
    roof_material: String,
    roof: Vec<Tri>,
    elements: Vec<(String, Vec<Tri>)>,
    facade: Vec<(String, Vec<Tri>)>,
}

fn folders() -> Vec<PathBuf> {
    let Some(list) = env::var_os("O3E_SYNTHETIC") else {
        // Straight to the stream, because the harness hides captured output.
        let _ = writeln!(std::io::stderr(), "SKIPPED: O3E_SYNTHETIC is not set");
        return Vec::new();
    };
    let folders: Vec<_> = env::split_paths(&list).collect();
    assert!(!folders.is_empty());
    folders
}

fn number(v: &Value, key: &str) -> f64 {
    v.field(key).unwrap().num().unwrap()
}
fn text(v: &Value, key: &str) -> String {
    v.field(key).unwrap().str().unwrap().to_owned()
}
fn triangles(v: &Value) -> Vec<Tri> {
    let rows = v.list().unwrap().iter();
    rows.map(|r| {
        let x: Vec<f64> = r.list().unwrap().iter().map(|x| x.num().unwrap()).collect();
        [[x[0], x[1], x[2]], [x[3], x[4], x[5]], [x[6], x[7], x[8]]]
    })
    .collect()
}
fn sheets(v: &Value) -> Vec<(String, Vec<Tri>)> {
    let rows = v.list().unwrap().iter();
    rows.map(|r| {
        let [name, tris] = r.list().unwrap() else {
            panic!("sheet")
        };
        (name.str().unwrap().to_owned(), triangles(tris))
    })
    .collect()
}

fn truth(folder: &Path) -> BTreeMap<String, Truth> {
    let doc = parse_manifest(&fs::read(folder.join("truth.json")).unwrap()).unwrap();
    let rows = doc.field("buildings").unwrap().dict().unwrap().iter();
    rows.map(|(key, v)| {
        let cell = v.field("cell").unwrap().pair().unwrap();
        let floors = v.field("floors").unwrap();
        let foot = v.field("foot").unwrap().list().unwrap();
        let mut numbers: BTreeMap<_, _> = ["area", "base_z", "eave_z", "top_z"]
            .map(|k| (k, number(v, k)))
            .into();
        numbers.insert("z0", number(floors, "z0"));
        numbers.insert("floors", 1. + number(floors, "upper"));
        let t = Truth {
            name: text(v, "name"),
            cell: (cell[0] as i32, cell[1] as i32),
            foot: foot.iter().map(|p| p.pair().unwrap()).collect(),
            numbers,
            roof_material: text(v, "roof_material"),
            roof: triangles(v.field("roof").unwrap()),
            elements: sheets(v.field("roof_elements").unwrap()),
            facade: sheets(v.field("facade").unwrap()),
        };
        (key.to_string(), t)
    })
    .collect()
}

fn open(folder: &Path) -> Site {
    Site::open(&folder.join("site"), None, None).unwrap()
}
fn every(site: &Site) -> Vec<(i32, i32)> {
    site.cells.keys().copied().collect()
}

fn distance(a: Point, b: Point) -> f64 {
    ((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2) + (a[2] - b[2]).powi(2)).sqrt()
}
fn cross([a, b, c]: Tri) -> Point {
    let (x, y, z) = (b[0] - a[0], b[1] - a[1], b[2] - a[2]);
    let (u, v, w) = (c[0] - a[0], c[1] - a[1], c[2] - a[2]);
    [y * w - z * v, z * u - x * w, x * v - y * u]
}
fn surface(tris: &[Tri]) -> f64 {
    tris.iter()
        .map(|&t| 0.5 * distance(cross(t), [0.; 3]))
        .sum()
}
fn expanded(part: &Part) -> Vec<Tri> {
    part.t
        .iter()
        .map(|t| t.map(|i| part.p[i as usize]))
        .collect()
}

fn dot(a: Point, b: Point) -> f64 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn along(a: Point, b: Point, t: f64) -> Point {
    [0, 1, 2].map(|i| a[i] + t * (b[i] - a[i]))
}

fn to_triangle(p: Point, t: Tri) -> f64 {
    let n = cross(t);
    let from = |a: Point| [p[0] - a[0], p[1] - a[1], p[2] - a[2]];
    let sides = [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])];
    let inside = |&(a, b): &(Point, Point)| dot(cross([a, b, p]), n) >= 0.;
    if dot(n, n) > 0. && sides.iter().all(inside) {
        return dot(from(t[0]), n).abs() / dot(n, n).sqrt();
    }
    let edge = |&(a, b): &(Point, Point)| {
        let d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
        let k = dot(from(a), d) / dot(d, d).max(1e-18);
        distance(p, along(a, b, k.clamp(0., 1.)))
    };
    sides.iter().map(edge).fold(f64::INFINITY, f64::min)
}

/// Largest distance from a corner of `a` to the surface of `b`.
fn furthest(a: &[Tri], b: &[Tri]) -> f64 {
    let near = |p: &Point| {
        let beside =
            |t: &&Tri| t.iter().any(|q| q[0] < p[0] + 0.1) && t.iter().any(|q| q[0] > p[0] - 0.1);
        let far = b.iter().filter(beside).map(|&t| to_triangle(*p, t));
        far.fold(f64::INFINITY, f64::min)
    };
    a.iter().flatten().map(near).fold(0., f64::max)
}

fn compare(what: &str, got: &[Tri], want: &[Tri]) {
    // Both sides can cut a flat wall differently and hold or lack slivers
    // below the 1 mm grid. The area shows a missing or doubled triangle.
    let (a, b) = (furthest(got, want), furthest(want, got));
    assert!(a < 0.003 && b < 0.003, "{what}: corners {a:.4} {b:.4} m");
    let (a, b) = (surface(got), surface(want));
    assert!(
        (a - b).abs() < 1e-3 * b + 0.01,
        "{what}: {a:.3} of {b:.3} m2"
    );
}

#[test]
fn full_buildings_equal_the_truth() {
    for folder in folders() {
        let (site, truth) = (open(&folder), truth(&folder));
        let batch = Batch::load(&site, &every(&site)).unwrap();
        let list = batch.list().unwrap();
        assert_eq!(list.len(), truth.len());
        assert!(batch.skipped().is_empty());
        for b in &list {
            let t = &truth[&b.id[2]];
            let name = &t.name;
            assert_eq!((b.refuse, b.cell), (None, t.cell), "{name}");
            // The truth keeps the ground floor in the frame of the chunk,
            // which is a few centimetres higher at this distance.
            let framed = site.cells[&b.cell].frame.is_some();
            let floor = if framed { 0.1 } else { 0.003 };
            for (key, got, slack) in [
                ("area", b.area, 0.1),
                ("base_z", b.base_z, 0.003),
                ("eave_z", b.eave_z, 0.003),
                ("top_z", b.top_z, 0.003),
                ("z0", b.z0, floor),
                ("floors", f64::from(b.floors), 0.),
            ] {
                let want = t.numbers[key];
                assert!((got - want).abs() <= slack, "{name} {key}: {got} {want}");
            }
            let line = |a: [f64; 2], b: [f64; 2]| -> Tri {
                let [a, b] = [a, b].map(|[x, y]| [x, y, 0.]);
                [a, b, b]
            };
            let next = t.foot.iter().cycle().skip(1);
            let ring: Vec<Tri> = t.foot.iter().zip(next).map(|(a, b)| line(*a, *b)).collect();
            let foot = b.foot.iter().map(|e| line([e[0], e[1]], [e[2], e[3]]));
            let foot: Vec<Tri> = foot.collect();
            let gap = furthest(&ring, &foot).max(furthest(&foot, &ring));
            assert!(gap < 0.003, "{name}: outline {gap}");

            let mut want: BTreeMap<&str, Vec<Tri>> = BTreeMap::new();
            for (material, tris) in t.facade.iter().chain(&t.elements) {
                want.entry(material).or_default().extend(tris);
            }
            if !t.roof.is_empty() {
                want.entry(&t.roof_material).or_default().extend(&t.roof);
                assert_eq!(b.roof, t.roof_material, "{name}");
            }
            want.retain(|_, tris| surface(tris) > 0.);
            let full = batch.full(b).unwrap();
            let names: BTreeSet<&str> = full.iter().map(|p| &*p.name).collect();
            assert_eq!(names, want.keys().copied().collect(), "{name}");
            assert!(names.contains(&*b.wall), "{name}");
            // (what a reader takes a far roof's colour from is what is drawn near)
            assert!(names.contains(&*b.roof), "{name}: {}", b.roof);
            for part in &full {
                compare(
                    &format!("{name} {}", part.name),
                    &expanded(part),
                    &want[&*part.name],
                );
                for (t, tri) in part.t.iter().zip(expanded(part)) {
                    let n = cross(tri);
                    let size = distance(n, [0.; 3]);
                    let side = part.n[t[0] as usize];
                    let cosine = (0..3).map(|i| n[i] * side[i]).sum::<f64>() / size;
                    assert!(size < 1e-3 || cosine > 0.9, "{name} {}: normal", part.name);
                }
            }
            let count: usize = full.iter().map(|p| p.p.len()).sum();
            assert_eq!(count, b.n_full as usize);
        }
    }
}

#[test]
fn every_roof_has_one_owner() {
    for folder in folders() {
        let (site, truth) = (open(&folder), truth(&folder));
        let batch = Batch::load(&site, &every(&site)).unwrap();
        let area = batch.roof_area();
        assert!(area.total > 1000.);
        assert!(area.unowned == 0. && area.double == 0., "{area:?}");
        let mut seen = BTreeSet::new();
        for b in batch.list().unwrap() {
            let t = &truth[&b.id[2]];
            assert!((b.cover - 1.).abs() < 0.001, "{}: {}", t.name, b.cover);
            assert!(b.closure < 0.003, "{}: {}", t.name, b.closure);
            // The attic falls to its back in the south, the gable to south and
            // north, and the place is turned by 2.9 degrees. The step has two
            // decks.
            let sloped = matches!(&*t.name, "attic" | "gable");
            assert_eq!((b.flat, b.down.is_none()), (!sloped, !sloped), "{}", t.name);
            assert!(b.down.map_or(true, |d| (d - 177.1).abs() < 0.05), "{b:?}");
            assert_eq!(b.one_way, t.name == "attic");
            let split = |t: &Tri| {
                let cell = |k: usize| ((t[0][k] + t[1][k] + t[2][k]) / 3. / 128.).floor() as i32;
                (cell(0), cell(1)) != b.cell
            };
            if t.roof.iter().any(split) {
                seen.insert("roof in the next cell");
            }
            if b.roof.starts_with("o3e_v_rc_") {
                seen.insert("coloured roof");
            }
            if !t.elements.is_empty() {
                seen.insert("roof elements");
            }
        }
        assert_eq!(seen.len(), 3, "the site no longer tests {seen:?}");
    }
}

#[test]
fn one_call_or_many() {
    for folder in folders() {
        let site = open(&folder);
        let all = Batch::load(&site, &every(&site)).unwrap();
        let mut rows = Vec::new();
        for cell in every(&site) {
            let one = Batch::load(&site, &[cell]).unwrap();
            for b in one.list().unwrap() {
                assert_eq!(b.cell, cell);
                assert_eq!(one.full(&b), all.full(&b));
                assert_eq!(one.plain(&b), all.plain(&b));
                rows.push(b);
            }
        }
        assert_eq!(rows, all.list().unwrap());

        let one = Batch::load(&site, &[rows[0].cell]).unwrap();
        let other = rows.iter().find(|b| b.cell != rows[0].cell).unwrap();
        assert_eq!(one.full(other), Err(Integrity("missing-building")));
        let past = Building {
            row: 4_000_000,
            ..rows[0].clone()
        };
        assert_eq!(one.full(&past), Err(Integrity("missing-building")));
        assert!(Batch::load(&site, &[(i32::MIN, i32::MAX)]).is_err());
    }
}

#[test]
fn plain_buildings_keep_everything() {
    for folder in folders() {
        let site = open(&folder);
        let batch = Batch::load(&site, &every(&site)).unwrap();
        let (mut full, mut plain) = (0, 0);
        for b in batch.list().unwrap() {
            let (rich, flat) = (batch.full(&b).unwrap(), batch.plain(&b).unwrap());
            full += b.n_full;
            plain += b.n_plain;
            assert_eq!(
                b.n_plain as usize,
                flat.iter().map(|p| p.p.len()).sum::<usize>()
            );
            assert!(b.n_plain <= b.n_full);
            // The same roof, and uncut walls around the same outline.
            let up = |parts: &[Part]| -> f64 {
                let tris = parts.iter().filter(|p| p.name == b.roof).flat_map(expanded);
                surface(&tris.collect::<Vec<_>>())
            };
            assert_eq!(up(&rich), up(&flat));
            let around: f64 = b
                .foot
                .iter()
                .map(|e| (e[2] - e[0]).hypot(e[3] - e[1]))
                .sum();
            let walls: Vec<Tri> = flat
                .iter()
                .filter(|p| p.name == b.wall)
                .flat_map(expanded)
                .collect();
            assert!(surface(&walls) > 0.99 * around * (b.eave_z - b.base_z));
            // Glass, doors and bands survive as pictures from the same atlas.
            let detail = |parts: &[Part]| parts.iter().any(|p| p.name == "o3e_v_gen_detail");
            assert_eq!(detail(&rich), detail(&flat));
        }
        assert!(plain * 5 < full, "{plain} of {full}");
    }
}

#[test]
fn near_cells() {
    for folder in folders() {
        let site = open(&folder);
        let grid = |a: std::ops::RangeInclusive<i32>, b: std::ops::RangeInclusive<i32>| {
            let all = a.flat_map(|x| b.clone().map(move |y| (x, y)));
            all.filter(|k| site.cells.contains_key(k))
                .collect::<Vec<_>>()
        };
        assert_eq!(site.near([10., 10., 20., 20.]), grid(-1..=1, -1..=1));
        assert_eq!(site.near([-10., 10., 20., 20.]), grid(-2..=1, -1..=1));
        assert_eq!(site.near([-1e300, -1e300, 1e300, 1e300]), every(&site));
        assert!(site.near([5000., 0., 5100., 100.]).is_empty());
        assert!(site.near([f64::NAN; 4]).is_empty());
    }
}

/// A copy of a site for one bad file.
struct Copy(PathBuf);
impl Copy {
    fn new(folder: &Path, name: &str) -> Self {
        let dir = PathBuf::from(env!("CARGO_TARGET_TMPDIR"))
            .join(format!("{name}-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        copy(&folder.join("site"), &dir);
        Self(dir)
    }
    fn open(&self) -> Result<Site, Error> {
        Site::open(&self.0, None, None)
    }
}
impl Drop for Copy {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}
fn copy(from: &Path, to: &Path) {
    fs::create_dir_all(to).unwrap();
    for e in fs::read_dir(from).unwrap() {
        let e = e.unwrap();
        let to = to.join(e.file_name());
        if e.file_type().unwrap().is_dir() {
            copy(&e.path(), &to);
        } else {
            fs::copy(e.path(), to).unwrap();
        }
    }
}

#[test]
fn one_changed_byte_is_refused() {
    for folder in folders() {
        let bad = Copy::new(&folder, "byte");
        let site = bad.open().unwrap();
        let area = bad.0.join("tiles").join(&site.area);
        let build = area.join(&site.pin[..16]);
        for (file, reason) in [
            (area.join("latest.json"), "release"),
            (build.join("pin.json"), "release"),
            (build.join("index.json"), "manifest"),
            (build.join("materials.json"), "materials"),
            (build.join("frame.json"), "frame-record"),
        ] {
            // Change one digit, so that the text still parses.
            let bytes = fs::read(&file).unwrap();
            let mut changed = bytes.clone();
            let i = changed.iter().rposition(u8::is_ascii_digit).unwrap();
            changed[i] = if changed[i] == b'1' { b'2' } else { b'1' };
            fs::write(&file, &changed).unwrap();
            assert_eq!(bad.open().err(), Some(Integrity(reason)), "{file:?}");
            fs::remove_file(&file).unwrap();
            assert!(bad.open().is_err(), "{file:?}");
            fs::write(&file, &bytes).unwrap();
        }
        let tables = bad.0.join("instr/facade_tables.json");
        let mut bytes = fs::read(&tables).unwrap();
        bytes.push(b' ');
        fs::write(&tables, &bytes).unwrap();
        assert_eq!(bad.open().err(), Some(Core(Code::TablesSha)));
        bytes.pop();
        fs::write(&tables, &bytes).unwrap();
        assert!(bad.open().is_ok());
    }
}

#[test]
fn objects_are_checked_at_every_read() {
    for folder in folders() {
        let bad = Copy::new(&folder, "object");
        let mut site = bad.open().unwrap();
        let cell = Batch::load(&site, &every(&site)).unwrap().list().unwrap()[0].cell;
        assert!(site.object(cell).is_ok());
        assert_eq!(site.object((99, 99)), Err(Integrity("missing-tile")));
        let sha = site.cells[&cell].sha.clone();
        let file = bad.0.join(format!("objects/{}/{sha}.o3i.br", &sha[..2]));
        let bytes = fs::read(&file).unwrap();
        let expect = |site: &Site, reason: Error, transient: bool| {
            assert_eq!(reason.transient(), transient, "{reason:?}");
            assert_eq!(site.object(cell), Err(reason.clone()));
            let near = site.near([-1e9, -1e9, 1e9, 1e9]);
            match Batch::load(site, &near) {
                Err(e) => assert!(transient && e == reason),
                // Pinned bytes that do not decode give up their cell only.
                Ok(batch) => {
                    assert!(!transient);
                    assert_eq!(batch.skipped().get(&cell), Some(&reason));
                    let list = batch.list().unwrap();
                    assert!(!list.is_empty() && list.iter().all(|b| b.cell != cell));
                }
            }
        };

        let mut flipped = bytes.clone();
        flipped[bytes.len() / 2] ^= 1;
        for changed in [&flipped[..], &bytes[1..], b""] {
            fs::write(&file, changed).unwrap();
            expect(&site, Integrity("stored"), true);
        }
        fs::remove_file(&file).unwrap();
        expect(&site, Io(std::io::ErrorKind::NotFound), true);
        #[cfg(unix)]
        {
            let aside = bad.0.join("aside");
            fs::write(&aside, &bytes).unwrap();
            std::os::unix::fs::symlink(&aside, &file).unwrap();
            expect(&site, Integrity("symlink"), true);
            fs::remove_file(&file).unwrap();
        }
        fs::write(&file, &bytes).unwrap();
        assert!(site.object(cell).is_ok());

        // An index that names the right file with another root or size.
        let (root, raw) = (site.cells[&cell].root, site.cells[&cell].raw);
        site.cells.get_mut(&cell).unwrap().root = [0; 32];
        expect(&site, Core(Code::Index), false);
        site.cells.get_mut(&cell).unwrap().root = root;
        site.cells.get_mut(&cell).unwrap().raw += 1;
        expect(&site, Integrity("brotli"), false);
        site.cells.get_mut(&cell).unwrap().raw = (4 << 20) + 1;
        expect(&site, Unsupported("object-size"), false);
        site.cells.get_mut(&cell).unwrap().raw = raw;
        site.cells.get_mut(&cell).unwrap().bytes += 1;
        expect(&site, Integrity("stored-size"), false);
    }
}

#[test]
fn a_pinned_build_outlives_the_next_one() {
    for folder in folders() {
        let bad = Copy::new(&folder, "pinned");
        let Site { area, pin, .. } = bad.open().unwrap();
        let latest = bad.0.join("tiles").join(&area).join("latest.json");
        let next = format!(
            r#"{{"build":"{0}","manifest_sha256":"{0}{0}{0}{0}"}}"#,
            "a".repeat(16)
        );
        fs::write(&latest, next).unwrap();
        assert!(bad.open().is_err());
        assert_eq!(
            Site::open(&bad.0, Some(&area), Some(&pin)).unwrap().pin,
            pin
        );
        let open = |area: &str, pin: &str| Site::open(&bad.0, Some(area), Some(pin)).err();
        assert_eq!(open("../x", &pin), Some(Usage));
        assert_eq!(open(&area, "../x"), Some(Integrity("digest")));
        assert_eq!(
            open(&area, &"a".repeat(64)),
            Some(Io(std::io::ErrorKind::NotFound))
        );

        // A second area needs a choice.
        let second = bad.0.join("tiles/second");
        fs::create_dir(&second).unwrap();
        fs::copy(&latest, second.join("latest.json")).unwrap();
        assert_eq!(bad.open().err(), Some(Unsupported("areas")));
    }
}

#[test]
fn audit_prints_counts_only() {
    for folder in folders() {
        let truth = truth(&folder);
        for flag in [None, Some("--json")] {
            let run = Command::new(env!("CARGO_BIN_EXE_o3e-audit"))
                .arg(folder.join("site"))
                .args(flag)
                .output()
                .unwrap();
            assert!(run.status.success() && run.stderr.is_empty(), "{run:?}");
            let out = String::from_utf8(run.stdout).unwrap();
            for (key, t) in &truth {
                for secret in [key, &t.name, key.split('/').next_back().unwrap()] {
                    // Short invented names are also words of the report.
                    if secret.len() > 6 {
                        assert!(!out.contains(secret), "{secret}");
                    }
                }
            }
            let site = open(&folder);
            for secret in [&site.area, &site.pin[..8], "o3e_v_", "lat", "lon"] {
                assert!(!out.contains(secret), "{secret}");
            }
            // The only numbers with a fraction are areas and shares.
            for word in out.split(|c: char| !(c.is_ascii_digit() || matches!(c, '.' | '-'))) {
                assert!(!word.starts_with('-') && word.split('.').nth(1).map_or(0, str::len) <= 4);
            }
            let count = format!("{}", truth.len());
            assert!(out.contains(&count));
            if flag.is_some() {
                let doc = parse_manifest(out.as_bytes()).unwrap();
                assert_eq!(number(&doc, "buildings"), truth.len() as f64);
                assert_eq!(number(&doc, "osm_id"), truth.len() as f64);
                assert_eq!(number(&doc, "closed_ring"), truth.len() as f64);
                assert_eq!(number(&doc, "accepted"), truth.len() as f64);
            }
        }
    }
}
