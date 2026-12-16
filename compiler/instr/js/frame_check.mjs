// Build gate and test oracle only. The worker has no dependency on this module.
import {gpuMesh, QMAX} from "./geom_decode.mjs";
import {quantise, BUDGET} from "./facade_quant.mjs";

export function classFrame(meshes, facade) {
  const lo = [Infinity,Infinity,Infinity], hi = [-Infinity,-Infinity,-Infinity];
  function sample(a,x) {
    if (!Number.isFinite(x)) throw Error("invalid frame input");
    if (facade) lo[a] = Math.min(lo[a],x);
    else if (x < lo[a]) lo[a] = x;
    if (x > hi[a]) hi[a] = x;
  }
  for (const m of meshes) {
    if (facade) {
      // Unreferenced vertices never enter part().
      for (const i of m.index) for (let a=0;a<3;a++) sample(a,m.position[3*i+a]);
    } else {
      for (let i=0;i<m.P.length;i+=3) {
        sample(0,m.P[i]*.001); sample(1,m.P[i+2]*.001); sample(2,-m.P[i+1]*.001);
      }
    }
  }
  if (!Number.isFinite(lo[0])) throw Error("empty frame");
  if (facade) for (let a=0;a<3;a++) lo[a] = Math.floor(lo[a]*1000)/1000;
  const extent = Math.max(...hi.map((x,a)=>x-lo[a]));
  return {lo, extent, step:Math.max(extent,1e-3)/QMAX};
}

export function checkFrame(cls,level,input,options={}) {
  const facade = cls === 2;
  const limit = facade ? BUDGET.dP_mm*1000 : level<2 ? 3100 : 2000;
  // Layout 2 requires mm geometry. Leave classic decoding in its own units.
  if (!facade && (options.qUm ?? 1000) !== 1000) {
    return {report:{class:cls, reason:"unsupported quantum",
      verdict:{fits:false, errorUm:null, budgetUm:limit, level, extent:null}}};
  }
  const {extent,...frame} = classFrame(input,facade);
  const meshes = facade ? quantise(input,{...options,frame}).meshes :
    input.map(m=>({...gpuMesh(m,1000,options.uvUnits??1,frame),material:m.material}));
  let error = 0;
  for (const m of meshes) error = Math.max(error,m.err.dP_m);
  const max_err_um = Math.ceil(error*1e6);
  const verdict = {fits:max_err_um<=limit, errorUm:max_err_um, budgetUm:limit, level, extent};
  const report = {class:cls,...frame,max_err_um,limit,verdict};
  if (options.strict && !verdict.fits) throw Error("208 frame over budget "+JSON.stringify(report));
  return {meshes,report};
}

export function tileFrames(frames) {
  return {frames, frameFits:frames.length>0 && frames.every(f=>f.verdict.fits)};
}
