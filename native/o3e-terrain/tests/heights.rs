use o3e_terrain::{
    decode, encode, quarter,
    set::{build, surface, Key, Plan},
    Edge, Error, Head, MAX_HEIGHT,
};
use std::collections::BTreeMap;

/// Small repeatable generator.
struct Rng(u64);
impl Rng {
    fn next(&mut self) -> u32 {
        self.0 = self
            .0
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        (self.0 >> 33) as u32
    }
    fn below(&mut self, n: u32) -> u32 {
        self.next() % n
    }
}

/// Hills with a flat lake and a step, in millimetres.
fn ground(w: usize, h: usize, seed: u64, noise: u32) -> Vec<i32> {
    let mut r = Rng(seed);
    let waves: Vec<[f64; 4]> = (0..12)
        .map(|i| {
            let f = 0.004 * 1.5f64.powi(i);
            let a = r.below(628) as f64 / 100.;
            [
                f * a.cos(),
                f * a.sin(),
                r.below(628) as f64 / 100.,
                30000. / 1.9f64.powi(i),
            ]
        })
        .collect();
    let mut out = Vec::new();
    for y in 0..h {
        for x in 0..w {
            let v: f64 = waves
                .iter()
                .map(|&[a, b, c, d]| d * (a * x as f64 + b * y as f64 + c).sin())
                .sum();
            let v = if v < -9000. {
                -9000.
            } else {
                v + if x > w * 2 / 3 { 4000. } else { 0. }
            };
            out.push(v as i32 + if noise > 0 { r.below(noise) as i32 } else { 0 });
        }
    }
    out
}

fn own(k: u8, step: u16) -> Head {
    Head {
        k,
        start: 0,
        child: false,
        restate: false,
        step,
        finer: 0,
        edges: [Edge::Step(step); 4],
    }
}

#[test]
fn a_tile_comes_back_within_half_a_step() {
    for k in 1..=8u8 {
        for (step, finer) in [
            (1u16, 0u8),
            (7, 3),
            (100, 0),
            (100, 1),
            (1000, 2),
            (65535, 0),
            (65535, 15),
        ] {
            for noise in [0, 50, 100_000] {
                let n = (1usize << k) + 1;
                let src = ground(n, n, u64::from(k) * 77 + u64::from(step), noise);
                let head = Head {
                    finer,
                    ..own(k, step)
                };
                let (bytes, seen) = encode(&head, &src, None).unwrap();
                let (read, h) = decode(&bytes, None).unwrap();
                assert_eq!((read, &h), (head, &seen));
                for (i, (a, b)) in h.iter().zip(&src).enumerate() {
                    // Posts of coarser halvings are more exact.
                    let depth = ((i / n) | (i % n)).trailing_zeros().min(u32::from(finer));
                    let step = (i32::from(step) >> depth).max(1);
                    assert!((a - b).abs() * 2 <= step + 1, "{k} {step} {a} {b}");
                }
            }
        }
    }
}

#[test]
fn flat_ground_costs_nothing() {
    let (bytes, _) = encode(&own(8, 100), &vec![1200; 257 * 257], None).unwrap();
    assert!(bytes.len() < 14 + 16 + 90, "{}", bytes.len());
}

#[test]
fn the_highest_and_lowest_places() {
    for v in [MAX_HEIGHT, -MAX_HEIGHT, 8_848_860, -10_935_000] {
        let src: Vec<i32> = (0..289).map(|i| if i % 2 == 0 { v } else { -v }).collect();
        let (bytes, h) = encode(&own(4, 1), &src, None).unwrap();
        assert_eq!(h, src);
        assert_eq!(decode(&bytes, None).unwrap().1, src);
    }
    let mut src = vec![0; 289];
    src[40] = MAX_HEIGHT + 1;
    assert_eq!(encode(&own(4, 1), &src, None).unwrap_err(), Error::Range);
}

#[test]
fn a_child_of_another_source() {
    let src = ground(65, 65, 5, 40);
    let parent = ground(33, 33, 9, 0);
    let coarse = encode(&own(5, 500), &parent, None).unwrap().1;
    let base = quarter(
        &encode(&own(6, 500), &ground(65, 65, 9, 0), None).unwrap().1,
        6,
        0,
        0,
    )
    .unwrap();
    assert_eq!(base.len(), coarse.len());
    let head = Head {
        k: 6,
        start: 5,
        child: true,
        restate: true,
        step: 20,
        finer: 0,
        edges: [Edge::Step(20); 4],
    };
    let (bytes, h) = encode(&head, &src, Some(&base)).unwrap();
    assert!(h.iter().zip(&src).all(|(a, b)| (a - b).abs() <= 10));
    assert_eq!(decode(&bytes, Some(&base)).unwrap(), (head, h));
    // The parent's posts are needed, all of them and only then.
    assert_eq!(decode(&bytes, None).unwrap_err(), Error::Base);
    assert_eq!(decode(&bytes, Some(&base[1..])).unwrap_err(), Error::Base);
    let alone = encode(&own(6, 20), &src, None).unwrap().0;
    assert_eq!(decode(&alone, Some(&base)).unwrap_err(), Error::Base);
}

/// The drawn height of every source post, times gap^2, from the tiles alone.
fn drawn(plan: &Plan, tiles: &BTreeMap<Key, Vec<u8>>) -> Vec<f64> {
    let (w, h) = plan.posts();
    let mut out = vec![f64::NAN; w * h];
    let mut stack: Vec<(Key, Option<Vec<i32>>)> = Vec::new();
    for y in 0..plan.roots.1 {
        for x in 0..plan.roots.0 {
            stack.push(((0, x, y), None));
        }
    }
    let cells = 1usize << plan.k;
    let mut used = 0;
    while let Some((key, base)) = stack.pop() {
        let (level, x, y) = key;
        let posts = decode(&tiles[&key], base.as_deref()).unwrap().1;
        used += 1;
        let gap = 1usize << (plan.levels - level);
        for (i, j) in [(0, 0), (1, 0), (0, 1), (1, 1)] {
            let part = quarter(&posts, plan.k, i, j).unwrap();
            let child = (level + 1, 2 * x + i, 2 * y + j);
            if tiles.contains_key(&child) {
                stack.push((child, Some(part)));
                continue;
            }
            let (half, side) = (cells / 2, cells / 2 + 1);
            for b in 0..=half * gap {
                for a in 0..=half * gap {
                    let (p, q) = ((a / gap).min(half - 1), (b / gap).min(half - 1));
                    let (u, v) = (
                        (a - p * gap) as f64 / gap as f64,
                        (b - q * gap) as f64 / gap as f64,
                    );
                    let at = |p: usize, q: usize| f64::from(part[q * side + p]);
                    let z = (at(p, q) * (1. - u) + at(p + 1, q) * u) * (1. - v)
                        + (at(p, q + 1) * (1. - u) + at(p + 1, q + 1) * u) * v;
                    let to =
                        ((y * cells + j * half) * gap + b) * w + (x * cells + i * half) * gap + a;
                    // Two tiles that meet draw the same edge, whatever their levels.
                    assert!(
                        out[to].is_nan() || (out[to] - z).abs() <= 2.,
                        "crack of {} mm",
                        out[to] - z
                    );
                    out[to] = z;
                }
            }
        }
    }
    assert_eq!(used, tiles.len(), "a tile without its parent");
    out
}

#[test]
fn every_source_height_is_within_the_tolerance_and_nothing_cracks() {
    for (k, levels, step, finer, tolerance, noise) in [
        (4, 4, 100, 0, 150, 0),
        (5, 3, 50, 1, 25, 30),
        (3, 5, 200, 4, 1000, 0),
        (6, 2, 10, 2, 2000, 0),
        (4, 3, 1000, 1, 500, 90),
    ] {
        let plan = Plan {
            k,
            levels,
            roots: (2, 1),
            step,
            finer,
            tolerance,
        };
        let (w, h) = plan.posts();
        let src = ground(w, h, 3, noise);
        let tiles = build(&plan, &src).unwrap();
        let all: usize = (0..=levels).map(|l| 2usize << (2 * l)).sum();
        println!(
            "{plan:?}: {} of {all} tiles, {} bytes",
            tiles.len(),
            tiles.values().map(Vec::len).sum::<usize>()
        );
        for (a, b) in drawn(&plan, &tiles).iter().zip(&src) {
            assert!(
                (a - f64::from(*b)).abs() <= f64::from(tolerance) + 0.5 + 1e-6,
                "{a} {b} {plan:?}"
            );
        }
        for (&(level, ..), tile) in &tiles {
            let coarser = (levels - level).min(finer);
            assert_eq!(Head::read(tile).unwrap().step, (step >> coarser).max(1));
        }
        // The crate's own drawing says the same as the plain one above.
        for (a, b) in drawn(&plan, &tiles)
            .iter()
            .zip(surface(&plan, &tiles).unwrap())
        {
            assert!((a - f64::from(b)).abs() <= 2.5, "{a} {b}");
        }
        let mut orphans = tiles.clone();
        orphans.remove(&(0, 1, 0));
        assert!(surface(&plan, &orphans).is_err());
        // Ground without any tile is an error as well, not height 0.
        orphans.retain(|&(level, x, _), _| (level, x) == (0, 0));
        assert_eq!(surface(&plan, &orphans).unwrap_err(), Error::Base);
        assert!(tiles.len() > 2);
        assert!(noise > 0 || tiles.len() < all, "flat parts need no tiles");
    }
}

#[test]
fn damaged_bytes_never_panic() {
    let src = ground(33, 33, 11, 90);
    let base = quarter(&encode(&own(5, 50), &src, None).unwrap().1, 5, 1, 0).unwrap();
    let head = Head {
        k: 5,
        start: 4,
        child: true,
        restate: true,
        step: 10,
        finer: 0,
        edges: [Edge::Step(3), Edge::Locked, Edge::Step(1), Edge::Step(10)],
    };
    let whole = [
        encode(&own(5, 10), &src, None).unwrap().0,
        encode(&head, &src, Some(&base)).unwrap().0,
    ];
    let mut r = Rng(1);
    let mut kinds = BTreeMap::new();
    for (i, good) in whole.iter().enumerate() {
        let base = (i == 1).then_some(&base[..]);
        for cut in 0..good.len() {
            let e = decode(&good[..cut], base);
            *kinds.entry(format!("{:?}", e.err())).or_insert(0) += 1;
        }
        for _ in 0..20_000 {
            let mut b = good.clone();
            for _ in 0..=r.below(3) {
                let at = r.below(b.len() as u32) as usize;
                b[at] = r.next() as u8;
            }
            let e = decode(&b, base);
            *kinds.entry(format!("{:?}", e.err())).or_insert(0) += 1;
        }
        let mut longer = good.clone();
        longer.push(0);
        assert_eq!(decode(&longer, base).unwrap_err(), Error::Tail);
        longer.extend([1; 9]);
        assert_eq!(decode(&longer, base).unwrap_err(), Error::Tail);
    }
    println!("{kinds:?}");
}

/// The same vectors as compiler/tests/test_instr_terrain.py, which writes them.
#[test]
fn the_python_reference_agrees() {
    let numbers = |s: &str| -> Option<Vec<i32>> {
        (s != "-").then(|| s.split(' ').map(|v| v.parse().unwrap()).collect())
    };
    let lines: Vec<_> = include_str!("vectors.txt").lines().skip(1).collect();
    assert_eq!(lines.len(), 10 * 5);
    for v in lines.chunks_exact(5) {
        let tile: Vec<u8> = (0..v[1].len() / 2)
            .map(|i| u8::from_str_radix(&v[1][2 * i..2 * i + 2], 16).unwrap())
            .collect();
        let (base, src, seen) = (
            numbers(v[2]),
            numbers(v[3]).unwrap(),
            numbers(v[4]).unwrap(),
        );
        let (head, h) = decode(&tile, base.as_deref()).unwrap();
        assert_eq!(h, seen, "{}", v[0]);
        assert_eq!(
            encode(&head, &src, base.as_deref()).unwrap(),
            (tile, seen),
            "{}",
            v[0]
        );
    }
}

#[test]
fn headers_and_heights_out_of_range_are_refused() {
    let src = ground(17, 17, 2, 9);
    let good = encode(&own(4, 10), &src, None).unwrap().0;
    for (at, value) in [
        (0, 0),
        (0, 2),
        (1, 0),
        (1, 9),
        (2, 1),
        (3, 2),
        (3, 4),
        (3, 8),
    ] {
        let mut b = good.clone();
        b[at] = value;
        assert_eq!(decode(&b, None).unwrap_err(), Error::Header, "{at} {value}");
    }
    // The nearest step lies above the highest height that is allowed.
    let mut src = vec![0; 289];
    src[144] = MAX_HEIGHT;
    assert_eq!(encode(&own(4, 4096), &src, None).unwrap_err(), Error::Range);
}
