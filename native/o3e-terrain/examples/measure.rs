//! Sizes of real ground at several tolerances. Input files: little-endian i32,
//! first the posts a side, then millimetres row by row.
//! `measure FOLDER EXTENSION SPACING_M THIN CELLS_LOG2`
use o3e_terrain::{
    decode, encode, quarter,
    set::{build, Plan},
    Edge, Head,
};
use std::{env, fs, time::Instant};

/// Bytes a tile adds in the container's table.
const ENTRY: usize = 64;

fn main() {
    let a: Vec<String> = env::args().skip(1).collect();
    let (spacing, thin, log2): (f64, usize, u8) = (
        a[2].parse().unwrap(),
        a[3].parse().unwrap(),
        a[4].parse().unwrap(),
    );
    let mut files: Vec<_> = fs::read_dir(&a[0])
        .unwrap()
        .map(|e| e.unwrap().path())
        .filter(|p| p.extension().is_some_and(|e| *e == *a[1]))
        .collect();
    files.sort();
    let side = (1usize << log2) + 1;
    let grounds: Vec<Vec<i32>> = files
        .iter()
        .map(|p| {
            let v: Vec<i32> = fs::read(p)
                .unwrap()
                .chunks_exact(4)
                .map(|c| i32::from_le_bytes(c.try_into().unwrap()))
                .collect();
            let w = v[0] as usize;
            (0..side)
                .flat_map(|y| (0..side).map(move |x| (x, y)))
                .map(|(x, y)| v[1 + y * thin * w + x * thin])
                .collect()
        })
        .collect();
    let km2 = ((side - 1) as f64 * spacing * thin as f64 / 1000.).powi(2);
    println!(
        "{} windows of {km2:.3} km2, posts every {} m",
        grounds.len(),
        spacing * thin as f64
    );
    if log2 == 8 {
        println!(
            "step mm | height error, rms mm | step between neighbours: rms error mm, source rms mm"
        );
        for step in [20u16, 50, 100, 200, 500] {
            let head = Head {
                k: 8,
                start: 0,
                child: false,
                restate: false,
                step,
                finer: 1,
                edges: [Edge::Step(step); 4],
            };
            let (mut e, mut d, mut own, mut n) = (0f64, 0f64, 0f64, 0f64);
            for g in &grounds {
                let h = encode(&head, g, None).unwrap().1;
                for i in (0..h.len()).filter(|i| i % side != 0) {
                    e += f64::from(h[i] - g[i]).powi(2);
                    own += f64::from(g[i] - g[i - 1]).powi(2);
                    d += f64::from(h[i] - h[i - 1] - g[i] + g[i - 1]).powi(2);
                    n += 1.;
                }
            }
            println!(
                "{step:5} | {:5.1} | {:5.1} {:5.1}",
                (e / n).sqrt(),
                (d / n).sqrt(),
                (own / n).sqrt()
            );
        }
    }
    println!("tolerance mm | step mm | k | KB per km2: mean, median, 90th | tiles kept | table share | decode MB/s of i32");
    for tolerance in [50u32, 100, 250, 500, 1000, 2000] {
        for (num, den) in [(2u32, 1u32)] {
            for k in [7u8, 8].into_iter().filter(|&k| k <= log2) {
                let plan = Plan {
                    k,
                    levels: log2 - k,
                    roots: (1, 1),
                    step: (tolerance * num / den).min(65535) as u16,
                    finer: 1,
                    tolerance,
                };
                let (mut kb, mut kept, mut table, mut posts) = (Vec::new(), 0, 0, 0);
                let mut spent = 0.;
                for g in &grounds {
                    let tiles = build(&plan, g).unwrap();
                    let bytes: usize = tiles.values().map(Vec::len).sum();
                    kb.push((bytes + tiles.len() * ENTRY) as f64 / 1000. / km2);
                    table += tiles.len() * ENTRY;
                    kept += tiles.len();
                    let t = Instant::now();
                    let mut stack = vec![((0u8, 0usize, 0usize), None::<Vec<i32>>)];
                    while let Some((key, base)) = stack.pop() {
                        let h = decode(&tiles[&key], base.as_deref()).unwrap().1;
                        posts += h.len();
                        for (i, j) in [(0, 0), (1, 0), (0, 1), (1, 1)] {
                            let c = (key.0 + 1, key.1 * 2 + i, key.2 * 2 + j);
                            if tiles.contains_key(&c) {
                                stack.push((c, Some(quarter(&h, k, i, j).unwrap())))
                            }
                        }
                    }
                    spent += t.elapsed().as_secs_f64();
                }
                kb.sort_by(f64::total_cmp);
                let mean = kb.iter().sum::<f64>() / kb.len() as f64;
                let all: usize =
                    (0..=log2 - k).map(|l| 1usize << (2 * l)).sum::<usize>() * grounds.len();
                println!("{tolerance:5} | {:5} | {k} | {mean:8.2} {:8.2} {:8.2} | {:3.0} % | {:4.1} % | {:.0}", plan.step, kb[kb.len() / 2], kb[kb.len() * 9 / 10],
                    100. * kept as f64 / all as f64, table as f64 / 10. / km2 / kb.len() as f64 / mean, posts as f64 * 4e-6 / spent);
            }
        }
    }
}
