// ABI 3, classic layout (wire version 2). No DOM dependencies.
export class CoreError extends Error {
  constructor(code, stage, chunk = "", offset = 0) {
    super("reader core " + stage + " (" + code + ")");
    Object.assign(this, {code, stage, chunk, offset});
  }
}
const invalid = () => { throw new CoreError(601,"add"); };
const encoder = new TextEncoder();
function add(e, alloc, fail, d, mesh) {
  if(!mesh) invalid();
  const {material,lo,step,pos,nrm,uv,index,uvHalf} = mesh;
  if (!(pos instanceof Uint16Array) || !(nrm instanceof Int8Array) ||
      !(uv instanceof (uvHalf ? Uint16Array : Float32Array)) ||
      typeof material !== "string" || material.length>255 || lo?.length!==3 || typeof step!=="number" ||
      [0,1,2].some(i=>typeof lo[i]!=="number")) invalid();
  const nv = pos.length/4;
  if (!nv || nv>1048576 || index?.length>3145728) throw new CoreError(312,"add");
  if (!Number.isInteger(nv) || nrm.length!==4*nv || uv.length!==2*nv ||
      !(index instanceof (nv>65535 ? Uint32Array : Uint16Array)) || !index.length) invalid();
  const name=encoder.encode(material);
  if(name.length>255 || new TextDecoder("utf-8",{ignoreBOM:true}).decode(name)!==material) invalid();
  const input = [name,pos,nrm,uv,index], pointers=[];
  try {
    for(const a of input){
      const p=a.byteLength ? alloc(a.byteLength) : 0;
      pointers.push(p);
      new Uint8Array(e.memory.buffer,p,a.byteLength).set(new Uint8Array(a.buffer,a.byteOffset,a.byteLength));
    }
    const v=new DataView(e.memory.buffer,d,72);
    v.setUint32(0,pointers[0],true); v.setUint32(4,name.length,true);
    for(let i=0;i<3;i++) v.setFloat64(8+i*8,lo[i],true);
    v.setFloat64(32,step,true); v.setUint8(40,uvHalf?7:3); v.setUint8(41,index.BYTES_PER_ELEMENT);
    v.setUint32(44,nv,true); v.setUint32(48,index.length,true);
    for(let i=1;i<5;i++) v.setUint32(48+4*i,pointers[i],true);
    fail();
  } finally {
    pointers.forEach((p,i)=>{if(p)e.o3e_free(p,input[i].byteLength);});
  }
}

export function instantiate(module) {
  function fresh(){
    const e=new WebAssembly.Instance(module).exports;
    if(e.o3e_abi_version?.()!==3) throw new CoreError(601,"abi");
    return e;
  }
  let instance=fresh();
  // One transaction, driven synchronously by decode or with worker checkpoints.
  function* transaction(obj,root,opts,facadeFn){
    const e=instance ??= fresh();
    let scratch=0, p=0, h=0, copy=0;
    const fail=stage=>{
      const code=e.o3e_last_error(scratch);
      if(!scratch) throw new CoreError(code,stage);
      const v=new DataView(e.memory.buffer,scratch,12);
      const tag=String.fromCharCode(...new Uint8Array(e.memory.buffer,scratch+2,4)).replaceAll("\0","");
      throw new CoreError(code,stage,tag,v.getUint32(8,true));
    };
    const alloc=n=>e.o3e_alloc(n)>>>0 || fail("alloc");
    try {
      if(!(obj instanceof Uint8Array) || typeof root!=="string" || !/^[a-f\d]{64}$/i.test(root)) throw new CoreError(601,"begin");
      if(obj.byteLength>64*1024*1024) throw new CoreError(104,"begin");
      if((opts.layout??0)!==0) throw new CoreError(601,"opts");
      const limit=opts.chunkLimit??524288, level=opts.level??obj[72]??0;
      if(!Number.isInteger(limit)||limit<1||limit>0xffffffff||!Number.isInteger(level)||level<0||level>2)
        throw new CoreError(601,"opts");
      const start=performance.now();
      scratch=alloc(192);
      p=alloc(obj.length||1);
      new Uint8Array(e.memory.buffer,p,obj.length).set(obj);
      const pin=scratch+16, op=pin+32, info=op+32, desc=info+40;
      new Uint8Array(e.memory.buffer,pin,32).set(root.match(/../g).map(x=>parseInt(x,16)));
      const v=new DataView(e.memory.buffer,op,32);
      v.setUint16(0,3,true); v.setUint8(3,level); v.setUint16(4,opts.noFacades?2:0,true);
      v.setUint32(8,limit,true);
      copy+=performance.now()-start;
      h=e.o3e_tile_begin(p,obj.length,pin,op,info);
      if(!h) fail("begin");
      const meta=new Uint32Array(e.memory.buffer,info,10).slice();
      yield "begin";
      if((meta[0]&4) && !opts.noFacades){
        if(!facadeFn) throw new CoreError(206,"facades");
        const payloads={};
        for(const [i,key] of ["FACD","BSHL","FMAT"].entries()){
          const off=meta[2+i*2];
          payloads[key]=obj.subarray(off,off+meta[3+i*2]);
        }
        const meshes=yield facadeFn(payloads);
        const before=performance.now();
        for(const m of meshes) add(e,alloc,()=>{
          if(e.o3e_tile_add_packed(h,desc)) fail("add");
        },desc,m);
        copy+=performance.now()-before;
      }
      if(e.o3e_tile_finish(h)) fail("finish");
      const out=e.o3e_tile_blob(h)>>>0, len=e.o3e_tile_blob_len(h);
      if(!out||!len) fail("blob");
      const before=performance.now();
      const blob=new Uint8Array(e.memory.buffer,out,len).slice().buffer;
      if(opts.stats) opts.stats.ms_copy=copy+performance.now()-before;
      return blob;
    } finally {
      if(h)e.o3e_tile_free(h);
      if(p)e.o3e_free(p,obj.length||1);
      if(scratch)e.o3e_free(scratch,192);
      if(e.memory.buffer.byteLength>256*1024*1024) instance=null;
    }
  }
  function failed(err){
    if(!(err instanceof CoreError) && !err?.cancelled) instance=null;
    throw err;
  }
  return {
    decode(obj,root,opts={},fn){
      const it=transaction(obj,root,opts,fn);
      try {
        let r=it.next();
        while(!r.done) r=it.next(r.value);
        return r.value;
      } catch(err){failed(err);}
    },
    async decodeAsync(obj,root,opts,fn,checkpoint){
      const it=transaction(obj,root,opts,fn);
      try {
        let r=it.next();
        while(!r.done){
          const value=await r.value;
          await checkpoint();
          r=it.next(value);
        }
        return r.value;
      } catch(err){it.return();failed(err);}
    },
    memoryBytes:()=>instance?.memory.buffer.byteLength??0
  };
}

const utf8=new TextDecoder("utf-8",{fatal:true,ignoreBOM:true});
export function readBlob(buf){
  const check=ok=>{if(!ok)throw new CoreError(601,"badBlob");};
  check(buf instanceof ArrayBuffer && buf.byteLength>=64 && buf.byteLength<=256*1024*1024);
  const v=new DataView(buf);
  const b=i=>v.getUint8(i), s=i=>v.getUint16(i,true), u=i=>v.getUint32(i,true), f=i=>v.getFloat64(i,true);
  const header={abi:s(4),layout:b(6),level:b(7),totalLen:u(8),flags:u(12),rulesVersion:u(16),
    nChunks:s(20),nMaterials:s(22),nDraws:u(24),nOversize:u(28),chunkLimit:u(32),namesOff:u(36),
    namesLen:u(40),chunksOff:u(44),drawsOff:u(48),dataOff:u(52),triangles:u(56)};
  const h=header, names=[],chunks=[],draws=[];
  check(u(0)===0x4f54334f && h.abi===2 && !h.layout && h.level<=2 && h.totalLen===buf.byteLength &&
    !h.rulesVersion && !u(60) && h.chunkLimit && h.namesOff===64 &&
    h.drawsOff===h.chunksOff+40*h.nChunks && h.dataOff===h.drawsOff+88*h.nDraws && h.dataOff<=h.totalLen);
  let p=64;
  function pad(){
    check(p<=h.totalLen);
    while(p%8) {check(p<h.totalLen && b(p)===0);p++;}
  }
  const end=p+h.namesLen;
  check(end<=h.chunksOff);
  for(let i=0;i<h.nMaterials;i++){
    check(p+2<=end);
    const n=s(p); p+=2; check(p+n<=end);
    try{names.push(utf8.decode(new Uint8Array(buf,p,n)));}catch{check(false);}
    p+=n;
  }
  check(p===end);pad();check(p===h.chunksOff && new Set(names).size===names.length);
  p=h.dataOff;
  let oversized=0, flags=0, indices=0;
  const counts=[0,0,0], seen=new Set(), used=new Set();
  let previous;
  for(let k=0;k<h.nChunks;k++){
    const o=h.chunksOff+40*k;
    const c={fmt:b(o),is:b(o+1),nDraws:s(o+2),firstDraw:u(o+4),nv:u(o+8),ni:u(o+12),
      posOff:u(o+16),nrmOff:u(o+20),uvOff:u(o+24),idxOff:u(o+28),bytes:u(o+32)};
    chunks.push(c);
    check([0,1,2,3,7].includes(c.fmt) && c.is===(c.nv>65535?4:2) && !u(o+36) &&
      c.nDraws && c.firstDraw===draws.length && draws.length+c.nDraws<=h.nDraws);
    if(c.bytes>h.chunkLimit) oversized++;
    check(c.nDraws===1 || (c.nv<=65535 && c.bytes<=h.chunkLimit));
    let bytes=0;
    for(const [off,n] of [[c.posOff,8*c.nv],[c.nrmOff,c.fmt&1?4*c.nv:0],
      [c.uvOff,c.fmt&2?(c.fmt&4?4:8)*c.nv:0],[c.idxOff,c.ni*c.is]]){
      check(off===(n?p:0)); bytes+=n;p+=n;pad();
    }
    check(bytes===c.bytes);
    let nv=0,ni=0;
    for(let j=0;j<c.nDraws;j++){
      const a=h.drawsOff+88*draws.length;
      const d={chunk:s(a),class:b(a+2),material:u(a+4),src:u(a+8),vtxBase:u(a+12),vtxCount:u(a+16),
        idxStart:u(a+20),idxCount:u(a+24),lo:[f(a+32),f(a+40),f(a+48)],step:f(a+56),
        qmin:[s(a+64),s(a+66),s(a+68)],qmax:[s(a+70),s(a+72),s(a+74)],rad2x4:u(a+80)+4294967296*u(a+84)};
      check(d.chunk===k && d.class<=2 && (!j || d.class===previous.class) && !b(a+3) && !u(a+28) &&
        !u(a+76) && d.material<names.length && d.vtxBase===nv && d.idxStart===ni && d.vtxCount &&
        d.idxCount && d.idxCount%3===0 && d.step>0 && [...d.lo,d.step].every(Number.isFinite) &&
        d.rad2x4<2**36 && d.qmin.every((x,i)=>x<=d.qmax[i]));
      if(previous) check(previous.class<d.class || (previous.class===d.class &&
        (chunks[previous.chunk].fmt<c.fmt || (chunks[previous.chunk].fmt===c.fmt && previous.src<d.src))));
      if(!used.has(d.material)){check(d.material===used.size);used.add(d.material);}
      previous=d; counts[d.class]++; seen.add(d.class+"/"+d.src);
      flags|=[1,2,12][d.class]; nv+=d.vtxCount;ni+=d.idxCount;
      draws.push(d);
    }
    check(nv===c.nv && ni===c.ni);indices+=ni;
  }
  check(p===h.totalLen && flags===h.flags && used.size===names.length && draws.length===h.nDraws &&
    seen.size===draws.length && draws.every(d=>d.src<counts[d.class]) &&
    oversized===h.nOversize && indices===3*h.triangles);
  return {header,names,chunks,draws};
}
