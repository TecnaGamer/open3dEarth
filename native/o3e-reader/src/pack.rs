//! Worker gpuMesh layout. Input tuple order already includes the writer's weld.
use crate::{
    error::{Code::*, Result},
    fmath::{js_max, js_round},
    geo2::Mesh,
    streams::vec_for,
};

pub enum Index {
    Short(Vec<[u16; 3]>),
    Long(Vec<[u32; 3]>),
}
pub struct Packed {
    pub lo: [f64; 3],
    pub step: f64,
    pub error: f64,
    pub pos: Vec<[u16; 4]>,
    pub nrm: Option<Vec<[i8; 4]>>,
    pub uv: Option<Vec<[f32; 2]>>,
    pub index: Index,
}
pub fn geometry(m: &Mesh, q_um: u64, uv_units: u64) -> Result<Packed> {
    let nv = m.p.len();
    if nv == 0 || q_um == 0 || uv_units == 0 {
        return Err(Count.at(0));
    }
    let scale = q_um as f64 / 1e6;
    let frame = |[x, y, z]: [f64; 3]| [x * scale, z * scale, -y * scale];
    let mut lo = [f64::INFINITY; 3];
    let mut hi = [f64::NEG_INFINITY; 3];
    for &p in &m.p {
        for ((l, h), x) in lo.iter_mut().zip(&mut hi).zip(frame(p)) {
            if !x.is_finite() {
                return Err(NonFinite.at(0));
            }
            if x < *l {
                *l = x
            }
            if x > *h {
                *h = x
            }
        }
    }
    let step = hi.iter().zip(lo).fold(1e-3, |s, (h, l)| js_max(s, h - l)) / 65535.;
    let mut pos = vec_for(nv)?;
    let mut error = 0.;
    for &p in &m.p {
        let mut row = [0; 4];
        for ((dst, x), l) in row.iter_mut().zip(frame(p)).zip(lo) {
            *dst = js_round((x - l) / step) as u16;
            let approx = (f64::from(*dst) * step + l) as f32;
            if !approx.is_finite() {
                return Err(NonFinite.at(0));
            }
            error = js_max(error, (f64::from(approx) - x).abs());
        }
        pos.push(row);
    }
    let mut nrm = None;
    if let Some(n) = &m.n {
        if n.len() != nv {
            return Err(Count.at(0));
        }
        let mut out = vec_for(nv)?;
        for &[x, y, z] in n {
            if ![x, y, z].iter().all(|a| a.abs() <= 127.) {
                return Err(Normal.at(0));
            }
            out.push([x as i8, z as i8, -y as i8, 0]);
        }
        nrm = Some(out);
    }
    let mut uv = None;
    if let Some(tex) = &m.uv {
        if tex.len() != nv {
            return Err(Count.at(0));
        }
        let mut out = vec_for(nv)?;
        for coord in tex {
            let row = coord.map(|x| (x / uv_units as f64) as f32);
            if !row.iter().all(|x| x.is_finite()) {
                return Err(NonFinite.at(0));
            }
            out.push(row);
        }
        uv = Some(out);
    }
    if m.t.iter().flatten().any(|&i| i as usize >= nv) {
        return Err(Vertex.at(0));
    }
    let index = if nv <= 65535 {
        let mut out = vec_for(m.t.len())?;
        for tri in &m.t {
            out.push(tri.map(|i| i as u16));
        }
        Index::Short(out)
    } else {
        let mut out = vec_for(m.t.len())?;
        out.extend_from_slice(&m.t);
        Index::Long(out)
    };
    Ok(Packed {
        lo,
        step,
        error,
        pos,
        nrm,
        uv,
        index,
    })
}
