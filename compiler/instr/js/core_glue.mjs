// ABI 4, classic and baked layouts. No DOM dependencies.
export class CoreError extends Error {
  constructor(code, stage, chunk = "", offset = 0) {
    super("reader core " + stage + " (" + code + ")");
    Object.assign(this, {code, stage, chunk, offset});
  }
}
export function instantiate(module) {
  function fresh(){
    const e=new WebAssembly.Instance(module).exports;
    if(e.o3e_abi_version?.()!==4) throw new CoreError(601,"abi");
    return e;
  }
  let instance=fresh();
  // A failed replacement invalidates even a previously loaded pin.
  function loadTables(bytes,sha){
    const e=instance ??= fresh();
    let p=0;
    try {
      if(!(bytes instanceof Uint8Array) || bytes.length>64*1024*1024 ||
         typeof sha!=="string" || !/^[a-f\d]{64}$/i.test(sha))throw new CoreError(601,"tables");
      p=e.o3e_alloc(bytes.length||1)>>>0;
      if(!p)throw new CoreError(600,"tables");
      const pin=e.o3e_alloc(32)>>>0;
      if(!pin)throw new CoreError(600,"tables");
      try {
        new Uint8Array(e.memory.buffer,p,bytes.length).set(bytes);
        new Uint8Array(e.memory.buffer,pin,32).set(sha.match(/../g).map(x=>parseInt(x,16)));
        const code=e.o3e_tables_load(p,bytes.length,pin);
        if(code)throw new CoreError(code,"tables");
      } finally {e.o3e_free(pin,32);}
    } catch(err){instance=null;throw err;}
    finally {if(p)e.o3e_free(p,bytes.length||1);}
  }
  // One transaction, driven synchronously by decode or with worker checkpoints.
  function* transaction(obj,root,opts){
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
      const layout=opts.layout??0, groups=layout===2?(opts.maxGroups??24):0;
      if((layout!==0 && layout!==2) || !Number.isInteger(groups) || groups<0 || groups>65535)
        throw new CoreError(601,"opts");
      const limit=opts.chunkLimit??524288, level=opts.level??obj[72]??0;
      if(!Number.isInteger(limit)||limit<1||limit>0xffffffff||!Number.isInteger(level)||level<0||level>2)
        throw new CoreError(601,"opts");
      const start=performance.now();
      scratch=alloc(128);
      p=alloc(obj.length||1);
      new Uint8Array(e.memory.buffer,p,obj.length).set(obj);
      const pin=scratch+16, op=pin+32, info=op+40;
      new Uint8Array(e.memory.buffer,pin,32).set(root.match(/../g).map(x=>parseInt(x,16)));
      const origin=opts.facOrigin;
      if(origin!=null && (!Array.isArray(origin)||origin.length!==3||
        ![0,1,2].every(i=>Number.isFinite(origin[i]))))throw new CoreError(601,"origin");
      const v=new DataView(e.memory.buffer,op,40);
      if(origin)for(let i=0;i<3;i++)v.setFloat64(16+8*i,origin[i],true);
      v.setUint16(0,4,true); v.setUint8(3,level); v.setUint16(4,(opts.noFacades?2:0)|(origin?1:0)|
        (opts.raw?4:0)|(opts.floatUV?8:0),true);
      v.setUint8(2,layout); v.setUint16(6,groups,true);
      v.setUint32(8,limit,true);
      copy+=performance.now()-start;
      h=e.o3e_tile_begin(p,obj.length,pin,op,info);
      if(!h) fail("begin");
      yield "begin";
      const buildings=new DataView(e.memory.buffer,info,40).getUint32(32,true);
      if(e.o3e_tile_finish(h)) fail("finish");
      let raw;
      if(opts.raw){
        const ptr=e.o3e_tile_raw(h,scratch)>>>0;
        if(!ptr)fail("raw");
        const length=new DataView(e.memory.buffer,scratch,4).getUint32(0,true);
        raw=new Uint8Array(e.memory.buffer,ptr,length).slice().buffer;
      }
      const out=e.o3e_tile_blob(h)>>>0, len=e.o3e_tile_blob_len(h);
      if(!out||!len) fail("blob");
      const before=performance.now();
      const blob=new Uint8Array(e.memory.buffer,out,len).slice().buffer;
      if(opts.stats) opts.stats.ms_copy=copy+performance.now()-before;
      if(opts.stats)opts.stats.buildings=buildings;
      if(raw)opts.raw.buffer=raw;
      return blob;
    } finally {
      if(h)e.o3e_tile_free(h);
      if(p)e.o3e_free(p,obj.length||1);
      if(scratch)e.o3e_free(scratch,128);
      if(e.memory.buffer.byteLength>256*1024*1024) instance=null;
    }
  }
  function failed(err){
    if(!(err instanceof CoreError) && !err?.cancelled) instance=null;
    throw err;
  }
  return {
    loadTables,
    decode(obj,root,opts={}){
      const it=transaction(obj,root,opts);
      try {
        let r=it.next();
        while(!r.done) r=it.next(r.value);
        return r.value;
      } catch(err){failed(err);}
    },
    async decodeAsync(obj,root,opts,checkpoint){
      const it=transaction(obj,root,opts);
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
export function readBlob(buf,expect={}){
  const baked=buf instanceof ArrayBuffer && buf.byteLength>=7 && new Uint8Array(buf,6,1)[0]===2;
  const check=(ok,reason="record")=>{
    if(!ok)throw new CoreError(601,"badBlob",baked || reason==="lay"?reason:"");
  };
  check(buf instanceof ArrayBuffer && buf.byteLength>=64 && buf.byteLength<=256*1024*1024);
  const v=new DataView(buf);
  const b=i=>v.getUint8(i), s=i=>v.getUint16(i,true), u=i=>v.getUint32(i,true), f=i=>v.getFloat64(i,true);
  const header={abi:s(4),layout:b(6),level:b(7),totalLen:u(8),flags:u(12),rulesVersion:u(16),
    nChunks:s(20),nMaterials:s(22),nDraws:u(24),nOversize:u(28),chunkLimit:u(32),namesOff:u(36),
    namesLen:u(40),chunksOff:u(44),drawsOff:u(48),dataOff:u(52),triangles:u(56)};
  const h=header, names=[],chunks=[],draws=[],frames=[];
  const hdr=baked?72:64, stride=baked?64:40;
  check((h.layout===0 || baked) && (expect.layout===undefined || expect.layout===h.layout),"lay");
  check(h.abi===4,"abi");
  check(u(0)===0x4f54334f && h.level<=2 && h.totalLen===buf.byteLength && h.totalLen>=hdr &&
    h.rulesVersion===1 && h.chunkLimit && h.namesOff===hdr && (!baked || !u(68)) &&
    h.drawsOff===h.chunksOff+stride*h.nChunks && h.dataOff===h.drawsOff+88*h.nDraws && h.dataOff<=h.totalLen,"header");
  // Optional FEAT follows the last aligned GPU array. Verify the claimed
  // extent before creating any per-draw run views into the transferred blob.
  const feat=u(60), features=[];
  let nRuns=0,run=0;
  if(feat){
    check(!(feat%8) && feat>=h.dataOff && feat+8<=h.totalLen && (h.flags&4),"feat");
    nRuns=u(feat);
    check(nRuns>=h.nDraws && nRuns<=h.triangles && !u(feat+4) && feat+12+12*nRuns<=h.totalLen,"feat");
  }
  let p=hdr;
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
  check(p===end && new Set(names).size===names.length);pad();
  if(baked){
    check(p===u(64) && p+8<=h.chunksOff,"frames");
    const n=u(p);
    check(n<=3 && !u(p+4) && p+8+48*n===h.chunksOff,"frames");
    p+=8;
    for(let i=0;i<n;i++,p+=48){
      const cls=u(p),lo=[f(p+8),f(p+16),f(p+24)],step=f(p+32),max_err_um=u(p+40);
      check(cls<=2 && (!i || frames[i-1].class<cls),"fcls");
      check(!u(p+4) && !u(p+44),"fpad");
      check(lo.every(Number.isFinite) && Number.isFinite(step) && step>0,"fval");
      check(max_err_um<=(cls===2 || h.level===2?2000:3100),"ferr");
      frames.push({class:cls,lo,step,max_err_um});
    }
  }
  check(p===h.chunksOff);
  p=h.dataOff;
  let oversized=0, flags=0, indices=0;
  const counts=[0,0,0], seen=new Set(), used=new Set();
  let previous;
  for(let k=0;k<h.nChunks;k++){
    const o=h.chunksOff+stride*k;
    const c={fmt:b(o),is:b(o+1),nDraws:s(o+2),firstDraw:u(o+4),nv:u(o+8),ni:u(o+12),
      posOff:u(o+16),nrmOff:u(o+20),uvOff:u(o+24),idxOff:u(o+28),bytes:u(o+32)};
    chunks.push(c);
    check([0,1,2,3,7].includes(c.fmt) && c.is===(c.nv>65535?4:2) && !u(o+36) &&
      c.nDraws && c.firstDraw===draws.length && draws.length+c.nDraws<=h.nDraws);
    let low,high,frameOff;
    if(baked){
      c.frame=u(o+52);
      check(c.frame<frames.length,"fidx");
      frameOff=u(64)+8+48*c.frame;
      check(!(expect.maxGroups>0) || c.nDraws<=expect.maxGroups,"cap");
      c.qmin=[s(o+40),s(o+42),s(o+44)];
      c.qmax=[s(o+46),s(o+48),s(o+50)];
      c.rad2x4=u(o+56)+4294967296*u(o+60);
      check(c.rad2x4<2**36,"radius");
      low=[65535,65535,65535];high=[0,0,0];
    }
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
      const first=u(a+28),count=u(a+76);
      check(first===run && (feat?count>0 && run+count<=nRuns:!count),"runs");
      if(feat){
        d.runs=new Uint32Array(buf,feat+8+12*run,3*count);
        let next=d.idxStart;
        for(let r=0;r<d.runs.length;r+=3){
          const n=d.runs[r+1];
          check(d.runs[r]===next && n && n%3===0,"runs");
          next+=n;
        }
        check(next===d.idxStart+d.idxCount,"runs");
        run+=count;
      }
      if(baked){
        check(d.class===frames[c.frame].class,"dcls");
        for(let i=0;i<32;i+=4)check(u(a+32+i)===u(frameOff+8+i),"dfrm");
        for(let i=0;i<3;i++){
          low[i]=Math.min(low[i],d.qmin[i]);
          high[i]=Math.max(high[i],d.qmax[i]);
        }
      }
      check(d.chunk===k && d.class<=2 && (!j || d.class===previous.class) && !b(a+3) &&
        d.material<names.length && d.vtxBase===nv && d.idxStart===ni && d.vtxCount &&
        d.idxCount && d.idxCount%3===0 && d.step>0 && [...d.lo,d.step].every(Number.isFinite) &&
        d.rad2x4<2**36 && d.qmin.every((x,i)=>x<=d.qmax[i]));
      if(previous) check(previous.class<d.class || (previous.class===d.class &&
        (chunks[previous.chunk].fmt<c.fmt || (chunks[previous.chunk].fmt===c.fmt && previous.src<d.src))));
      if(!used.has(d.material)){check(d.material===used.size);used.add(d.material);}
      previous=d; counts[d.class]++; seen.add(d.class+"/"+d.src);
      flags|=[1,2,4][d.class]; nv+=d.vtxCount;ni+=d.idxCount;
      draws.push(d);
    }
    if(baked)for(let i=0;i<3;i++)check(c.qmin[i]===low[i] && c.qmax[i]===high[i],"box");
    check(nv===c.nv && ni===c.ni);indices+=ni;
  }
  if(feat){
    check(p===feat && run===nRuns,"feat");
    p+=8+12*nRuns;
    const rows=u(p);p+=4;
    check(rows>0 && rows<=(1<<20) && p+14*rows<=h.totalLen,"ids");
    function text(){
      check(p+2<=h.totalLen,"ids");
      const n=s(p);p+=2;
      check(p+n<=h.totalLen,"ids");
      const data=new Uint8Array(buf,p,n);p+=n;
      try{return utf8.decode(data);}catch{check(false,"ids");}
    }
    for(let i=0;i<rows;i++){
      const triple=[text(),text(),text()];
      check(triple[0]==="building" && !!triple[1]===!!triple[2],"ids");
      features.push(Object.freeze(triple));
    }
    for(const d of draws){
      for(let r=2;r<d.runs.length;r+=3)
        check(d.class===2?d.runs[r]<rows:d.runs[r]===0xffffffff,"runs");
      if(d.class===2)d.features=features;
    }
    pad();
  }
  check(p===h.totalLen && flags===h.flags && used.size===names.length && draws.length===h.nDraws &&
    seen.size===draws.length && draws.every(d=>d.src<counts[d.class]) &&
    oversized===h.nOversize && indices===3*h.triangles);
  if(baked)check(frames.every(frame=>counts[frame.class]>0),"classes");
  return {header,names,chunks,draws,frames,features};
}
