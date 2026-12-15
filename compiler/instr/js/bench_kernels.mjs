import { existsSync } from "node:fs";

export function checkHold() {
  if (["HOLD","/home/tecnagamer/Documents/open3dearth/HOLD","/home/tecnagamer/Documents/open3dearth/research/places/r0/HOLD","/tmp/HOLD","/home/tecnagamer/HOLD","/home/tecnagamer/open3dearth-data/HOLD",
       "/home/tecnagamer/open3dearth-data/instr5/HOLD","research/places/r0/HOLD"].some(existsSync))
    throw Error("HOLD");
}

// Inputs are bounded synthetic benchmark data, not a public decoder.
export const boxes=8600, vertices=boxes*20, cells=vertices*4, width=800;
export function fixture(k) {
  let seed=0x381a5eed;
  const next=()=>seed=(Math.imul(seed,1664525)+1013904223)>>>0;
  if (k===1) {
    const a=new Uint8Array(cells*2);
    let j=0;
    for (let i=0;i<cells;i++) {
      const d=(next()>>>24)-128, z=(d<<1)^(d>>31);
      if (z>=128) a[j++]=z|128;
      a[j++]=z>=128 ? z>>>7 : z;
    }
    return a.slice(0,j);
  }
  if (k===2) {
    const a=new Float64Array(vertices*8);
    const rand=()=>next()/2**32;
    for (let j=0;j<a.length;j+=8) {
      for (let i=0;i<3;i++) a[j+i]=rand()*65535;
      const x=rand()-.5,y=rand()-.5,z=rand()-.5, len=Math.sqrt(x*x+y*y+z*z);
      a[j+3]=x/len; a[j+4]=y/len; a[j+5]=z/len;
      a[j+6]=rand()*3.875+.125; a[j+7]=rand()*3.875+.125;
    }
    a.set([1.5,2.75,0,0,-1,0,1+1/2048,1+3/2048]);
    return a;
  }
  const a=new Int32Array(boxes*9);
  for (let j=0;j<a.length;j+=9) {
    for (let i=0;i<3;i++) a[j+i]=4000+next()%56000;
    for (let i=3;i<6;i++) a[j+i]=1+next()%400;
    const x=next()>>>31 ? 3 : 4;
    a[j+6]=next()>>>31 ? x : -x;
    a[j+7]=next()>>>31 ? 7-x : x-7;
    a[j+8]=next()>>>24;
  }
  return a;
}

function decode(a,out) {
  let pos=0, row=0;
  for (let i=0;i<cells;i++) {
    let z=0,s=0,b;
    do { b=a[pos++]; z|=(b&127)<<s; s+=7; } while (b&128);
    if (i%width===0) row=0;
    row+=(z>>>1)^-(z&1);
    out[i]=row+(i<width ? 0 : out[i-width]);
  }
}

// Binary16 for the positive normal UV domain [1/8,4). Rounding a scaled
// significand at 2^52 gives nearest-even, including carries into the exponent.
function half(x) {
  const e=x>=2 ? 1 : x>=1 ? 0 : x>=.5 ? -1 : x>=.25 ? -2 : -3;
  const m=x*(e===1 ? 512 : e===0 ? 1024 : e===-1 ? 2048 : e===-2 ? 4096 : 8192);
  return (m+2**52-2**52)+(e+14)*1024;
}
function pack(a,out,bias) {
  for (let i=0,j=0;i<a.length;i+=8,j+=4) {
    out[j]=((a[i]+bias)|0) | ((a[i+1]+bias)<<16);
    out[j+1]=(a[i+2]+bias)|0;
    out[j+2]=(Math.floor(127*a[i+3]+.5)&255) | ((Math.floor(127*a[i+4]+.5)&255)<<8)
      | ((Math.floor(127*a[i+5]+.5)&255)<<16);
    out[j+3]=half(a[i+6]) | (half(a[i+7])<<16);
  }
}

// Corner bits: along wall, up, out. Five flat-shaded faces, fixed
// index pattern (0,1,2, 0,2,3) per four vertices.
const corners=new Uint8Array([4,5,7,6, 6,7,3,2, 0,1,5,4, 0,4,6,2, 5,1,3,7]);
function emit(a,out) {
  let j=0;
  for (let i=0;i<a.length;i+=9) {
    const dx=a[i+6],dy=a[i+7],nx=Math.round(dx*25.4),ny=Math.round(dy*25.4);
    for (let f=0;f<5;f++) {
      const x=f===0 ? ny : f===3 ? -nx : f===4 ? nx : 0;
      const y=f===0 ? -nx : f===3 ? -ny : f===4 ? ny : 0;
      const normal=(x&255) | ((y&255)<<8)
        | ((f===1 ? 127 : f===2 ? 129 : 0)<<16);
      for (let c=0;c<4;c++) {
        const b=corners[4*f+c], u=b&1 ? a[i+3] : 0, w=b&4 ? a[i+5] : 0;
        out[j++]=(a[i]+dx*u+dy*w) | ((a[i+1]+dy*u-dx*w)<<16);
        out[j++]=(a[i+2]+(b&2 ? a[i+4]*5 : 0)) | (a[i+8]<<16);
        out[j++]=normal;
        out[j++]=(c===1||c===2 ? 0x3c00 : 0) | (c>=2 ? 0x3c000000 : 0);
      }
    }
  }
}

export function javascript(k,a,bias=.5) {
  const out=new Int32Array(cells);
  const run=k===1 ? ()=>decode(a,out) : k===2 ? ()=>pack(a,out,bias) : ()=>emit(a,out);
  return {run,out};
}
