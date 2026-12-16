//! Sole O3TO layout writer. Plan all aligned arenas before allocating the blob.
use crate::{
    bytes::Reader,
    error::{Code::*, Result},
    pack::{Index, Packed},
    streams::*,
};
use std::io::Write;
pub(crate) struct Draw {
    pub class: u8,
    pub src: usize,
    pub name: String,
    pub lo: [f64; 3],
    pub step: f64,
    pub half: bool,
    pub data: [Vec<u8>; 4],
}
impl Draw {
    pub fn geometry(class: u8, src: usize, name: String, p: Packed) -> Result<Self> {
        macro_rules! encode {
            ($a:expr) => {{
                let rows = $a;
                let mut bytes = vec_for(std::mem::size_of_val(rows.as_slice()))?;
                for x in rows.iter().flatten() {
                    bytes.extend_from_slice(&x.to_le_bytes())
                }
                bytes
            }};
        }
        let idx = match p.index {
            Index::Short(t) => encode!(t),
            Index::Long(t) => encode!(t),
        };
        Ok(Self {
            class,
            src,
            name,
            lo: p.lo,
            step: p.step,
            half: false,
            data: [
                encode!(p.pos),
                encode!(p.nrm.unwrap_or_default()),
                encode!(p.uv.unwrap_or_default()),
                idx,
            ],
        })
    }
    fn fmt(&self) -> u8 {
        u8::from(!self.data[1].is_empty())
            | (u8::from(!self.data[2].is_empty()) << 1)
            | (u8::from(self.half) << 2)
    }
    fn nv(&self) -> usize {
        self.data[0].len() / 8
    }
    fn width(&self) -> usize {
        if self.nv() > 65535 {
            4
        } else {
            2
        }
    }
    fn ni(&self) -> usize {
        if self.width() == 2 {
            self.data[3].len() / 2
        } else {
            self.data[3].len() / 4
        }
    }
    fn bounds(&self, w: &mut &mut [u8]) -> Result<()> {
        let mut low = [u16::MAX; 3];
        let mut high = [0u16; 3];
        let mut r = Reader::new(&self.data[0]);
        while r.remaining() > 0 {
            for (l, h) in low.iter_mut().zip(&mut high) {
                let q = r.u16()?;
                *l = (*l).min(q);
                *h = (*h).max(q);
            }
            r.u16()?;
        }
        let mut radius = 0;
        let mut r = Reader::new(&self.data[0]);
        while r.remaining() > 0 {
            let mut s = 0u64;
            for (l, h) in low.into_iter().zip(high) {
                let q = u64::from(r.u16()?);
                let mid = u64::from(l).checked_add(h.into()).ok_or(Range.at(0))?;
                let delta = q.checked_mul(2).ok_or(Range.at(0))?.abs_diff(mid);
                s = s
                    .checked_add(delta.checked_mul(delta).ok_or(Range.at(0))?)
                    .ok_or(Range.at(0))?;
            }
            radius = radius.max(s);
            r.u16()?;
        }
        for q in low.into_iter().chain(high) {
            put(w, &q.to_le_bytes())?
        }
        words(w, &[0])?;
        put(w, &radius.to_le_bytes())
    }
}
#[derive(Default)]
struct Chunk {
    class: u8,
    fmt: u8,
    first: usize,
    count: usize,
    nv: usize,
    ni: usize,
    bytes: usize,
    lengths: [usize; 4],
    offsets: [usize; 4],
}
fn align(n: usize) -> Result<usize> {
    Ok(sum(n, 7)? & !7)
}
fn put(w: &mut &mut [u8], b: &[u8]) -> Result<()> {
    w.write_all(b).map_err(|_| Allocation.at(0))
}
fn words(w: &mut &mut [u8], values: &[usize]) -> Result<()> {
    for &v in values {
        put(
            w,
            &u32::try_from(v)
                .map_err(|_| Allocation.at(0))?
                .to_le_bytes(),
        )?
    }
    Ok(())
}
fn tail(b: &mut [u8], off: usize) -> Result<&mut [u8]> {
    b.get_mut(off..).ok_or(Allocation.at(off))
}
pub(crate) fn write(mut draws: Vec<Draw>, level: u8, limit: usize) -> Result<Vec<u8>> {
    // Unique src within class makes this total order independent of sort stability.
    draws.sort_unstable_by_key(|d| (d.class, d.fmt(), d.src));
    let mut chunks: Vec<Chunk> = vec_for(draws.len().min(65535))?;
    let mut materials = std::collections::HashMap::new();
    materials
        .try_reserve(draws.len())
        .map_err(|_| Allocation.at(0))?;
    let mut names = vec_for(draws.len())?;
    let mut names_len = 0;
    let mut flags = 0u32;
    let mut triangles = 0;
    for (i, d) in draws.iter().enumerate() {
        if !materials.contains_key(&d.name) {
            if names.len() == 65535 {
                return Err(Allocation.at(0));
            }
            materials.insert(&d.name, names.len());
            names.push(&d.name);
            names_len = sum(names_len, sum(2, d.name.len())?)?;
        }
        flags |= match d.class {
            0 => 1,
            1 => 2,
            _ => 12,
        };
        triangles = sum(triangles, d.ni() / 3)?;
        let bytes = d.data.iter().try_fold(0, |s, v| sum(s, v.len()))?;
        let split = match chunks.last() {
            None => true,
            Some(c) => {
                c.class != d.class
                    || c.fmt != d.fmt()
                    || sum(c.bytes, bytes)? > limit
                    || sum(c.nv, d.nv())? > 65535
            }
        };
        if split {
            if chunks.len() == 65535 {
                return Err(Allocation.at(0));
            }
            chunks.push(Chunk {
                class: d.class,
                fmt: d.fmt(),
                first: i,
                ..Default::default()
            });
        }
        let c = chunks.last_mut().ok_or(Allocation.at(0))?;
        c.nv = sum(c.nv, d.nv())?;
        c.ni = sum(c.ni, d.ni())?;
        c.count = sum(c.count, 1)?;
        c.bytes = sum(c.bytes, bytes)?;
        for (n, a) in c.lengths.iter_mut().zip(&d.data) {
            *n = sum(*n, a.len())?
        }
    }
    let co = align(sum(64, names_len)?)?;
    let dr = sum(co, product(40, chunks.len())?)?;
    let data = sum(dr, product(88, draws.len())?)?;
    let mut end = data;
    let mut oversized = 0;
    for c in &mut chunks {
        oversized = sum(oversized, usize::from(c.bytes > limit))?;
        for (off, n) in c.offsets.iter_mut().zip(c.lengths) {
            if n != 0 {
                *off = end;
                end = align(sum(end, n)?)?
            }
        }
    }
    if end > 256 << 20 {
        return Err(Allocation.at(0));
    }
    let mut blob = filled(end, 0u8)?;
    let mut w = blob.as_mut_slice();
    put(&mut w, b"O3TO")?;
    put(&mut w, &[2, 0, 0, level])?;
    words(&mut w, &[end, flags as usize, 0])?;
    put(&mut w, &(chunks.len() as u16).to_le_bytes())?;
    put(&mut w, &(names.len() as u16).to_le_bytes())?;
    words(
        &mut w,
        &[
            draws.len(),
            oversized,
            limit,
            64,
            names_len,
            co,
            dr,
            data,
            triangles,
            0,
        ],
    )?;
    for name in names {
        put(&mut w, &(name.len() as u16).to_le_bytes())?;
        put(&mut w, name.as_bytes())?;
    }
    for (k, c) in chunks.iter().enumerate() {
        let group = draws
            .get(c.first..sum(c.first, c.count)?)
            .ok_or(Allocation.at(0))?;
        let width = if c.nv > 65535 { 4 } else { 2 };
        let mut w = tail(&mut blob, sum(co, product(k, 40)?)?)?;
        put(&mut w, &[c.fmt, width])?;
        put(&mut w, &(c.count as u16).to_le_bytes())?;
        words(&mut w, &[c.first, c.nv, c.ni])?;
        words(&mut w, &c.offsets)?;
        words(&mut w, &[c.bytes, 0])?;
        for (a, &off) in c.offsets.iter().take(3).enumerate() {
            if off == 0 {
                continue;
            }
            let mut w = tail(&mut blob, off)?;
            for d in group {
                put(&mut w, d.data.get(a).ok_or(Allocation.at(0))?)?
            }
        }
        let mut base = 0;
        let mut start = 0;
        for (j, d) in group.iter().enumerate() {
            let mut w = tail(&mut blob, sum(dr, product(sum(c.first, j)?, 88)?)?)?;
            put(&mut w, &(k as u16).to_le_bytes())?;
            put(&mut w, &[d.class, 0])?;
            let mat = *materials.get(&d.name).ok_or(Material.at(0))?;
            words(&mut w, &[mat, d.src, base, d.nv(), start, d.ni(), 0])?;
            for v in d.lo.into_iter().chain([d.step]) {
                put(&mut w, &v.to_le_bytes())?
            }
            d.bounds(&mut w)?;
            let mut w = tail(&mut blob, sum(c.offsets[3], product(start, d.width())?)?)?;
            if base == 0 {
                put(&mut w, &d.data[3])?
            } else {
                let mut r = Reader::new(&d.data[3]);
                while r.remaining() > 0 {
                    let rebased =
                        u16::try_from(sum(base, r.u16()? as usize)?).map_err(|_| Vertex.at(0))?;
                    put(&mut w, &rebased.to_le_bytes())?;
                }
            }
            base = sum(base, d.nv())?;
            start = sum(start, d.ni())?;
        }
    }
    Ok(blob)
}
