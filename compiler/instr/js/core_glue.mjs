// Format 2. Match compiler/web/manifest.py before the reader adds runtime
// properties to the index. Stringify keys individually (numeric property
// names would otherwise be reordered), with default UTF-16 sort order.
export function canonicalManifest(index) {
  function encode(value) {
    if(Array.isArray(value))return "["+value.map(encode).join(",")+"]";
    if(value!==null && typeof value==="object"){
      const keys=Object.keys(value).sort();
      return "{"+keys.map(k=>encode(k)+":"+encode(value[k])).join(",")+"}";
    }
    if(typeof value==="number" && !(Math.abs(value)<2**53))throw Error("unsafe manifest number");
    if(typeof value==="string" && /[\ud800-\udfff]/u.test(value))throw Error("invalid manifest Unicode");
    return JSON.stringify(value);
  }
  const {build,...body}=index;
  return new TextEncoder().encode(encode(body));
}

export async function verifyDigest(bytes,expected,what){
  const digest=new Uint8Array(await crypto.subtle.digest("SHA-256",bytes));
  const hex=Array.from(digest,b=>b.toString(16).padStart(2,"0")).join("");
  if(hex!==expected)throw Error(what+" digest mismatch, reload needed");
}

const sha=s=>typeof s==="string" && /^[a-f0-9]{64}$/.test(s);
const framePin=s=>typeof s==="string" && /^sha256:[a-f0-9]{64}$/.test(s);
const same=(a,b)=>Array.isArray(a)&&a.length===b.length&&a.every((v,i)=>v===b[i]);

// Format 2 binds the two inputs to the same verified index. Fetch once,
// then compile exactly the checked buffer. A streamed compile would start
// before the final byte was authenticated.
export async function compileReader(wasmUrl,wasmSha256,tablesUrl,tablesSha256){
  async function checked(url,pin,name){
    const response=await fetch(url);
    if(!response.ok)throw Error(name+" "+response.status);
    const bytes=new Uint8Array(await response.arrayBuffer());
    await verifyDigest(bytes,pin,name);
    return bytes;
  }
  const [wasm,tables]=await Promise.all([
    checked(wasmUrl,wasmSha256,"reader wasm"),
    tablesUrl?checked(tablesUrl,tablesSha256,"facade tables"):null
  ]);
  return {module:await WebAssembly.compile(wasm),tables};
}

// Column-major chunk-to-site transform, same test as scan.check_facade_frame.
function rigid(m){
  if(!Array.isArray(m)||m.length!==16||!m.every(Number.isFinite)||
     m[3]!==0||m[7]!==0||m[11]!==0||m[15]!==1)return false;
  for(let i=0;i<3;i++)for(let j=0;j<3;j++){
    const dot=m[i]*m[j]+m[i+4]*m[j+4]+m[i+8]*m[j+8];
    if(Math.abs(dot-Number(i===j))>1e-9)return false;
  }
  return m[0]*(m[5]*m[10]-m[6]*m[9])-m[4]*(m[1]*m[10]-m[2]*m[9])+m[8]*(m[1]*m[6]-m[2]*m[5])>0;
}

export function verifyFrames(index,format2){
  let framed=false;
  for(const n of index.nodes){
    if("frame" in n || "frame" in (n.geo??{}) || "frame" in (n.obj??{}))
      throw Error("frame outside facade "+n.id);
    if("frame" in (n.fac??{})){
      if(n.lvl!==2||!rigid(n.fac.frame))throw Error("invalid facade frame "+n.id);
      framed=true;
    }
  }
  const want=[format2?"o3e-tile-o3i@2":"o3e-facades-o3i@1"];
  if(framed)want.push("o3e-facade-frame@1");
  const have=format2?index.requires:index.requires?.filter(r=>r!=="o3e-geom-o3i@1");
  if(!same(have,want))throw Error("incorrect tile or facade frame requirements");
}

const objectSize=n=>Number.isInteger(n)&&n>0&&n<=64*1024*1024;
const int32=x=>Number.isInteger(x)&&x>=-2147483648&&x<=2147483647;
function validKey(k){
  return Array.isArray(k)&&k.length===3&&[0,1,2].includes(k[0])&&int32(k[1])&&int32(k[2]);
}

// Verify before deriving any runtime fields on the freshly parsed nodes.
export async function verifyManifest(index,pin,materials){
  if(!sha(pin.manifest_sha256)||pin.manifest_sha256.slice(0,16)!==index.build||index.build!==pin.build)
    throw Error("invalid format-2 manifest pointer");
  await verifyDigest(canonicalManifest(index),pin.manifest_sha256,"manifest");
  const m=index.manifest,ob=index.objects;
  if("manifest_sha256" in index||m?.version!==1||!framePin(m.frame)||
     !Number.isInteger(m.crs_epsg)||m.crs_epsg<=0||!same(m.cell_m,[2048,512,128])||
     !sha(m.daylight_sha256)||!(m.store_plan_sha256===null||sha(m.store_plan_sha256))||
     index.materials!=="materials.json"||ob?.format!==2||ob.worker!=="instr/tile_worker.mjs"||
     ob.encoding!=="br"||ob.dir!=="o"||
     index.axes!=="glTF (x, y, z) = (east, up, -north) metres, level frame"||
     "geoms" in index||"facades" in index)throw Error("invalid format-2 manifest metadata");
  await verifyDigest(materials,m.materials_sha256,"material");
  verifyFrames(index,true);

  // Recreate build.link_nodes, including floor division for negative cells.
  const children=new Map(),roots=[];
  for(const n of index.nodes){
    const key=n.id.split("_").map(Number);
    if(!validKey(key)||key.join("_")!==n.id||key[0]!==n.lvl||children.has(n.id))
      throw Error("invalid or duplicate tile key "+n.id);
    children.set(n.id,[]);
    const b=n.bbox;
    if(!Array.isArray(b)||b.length!==6||!b.every(Number.isFinite)||
       b[0]>b[3]||b[1]>b[4]||b[2]>b[5]||!Number.isFinite(n.err)||n.err<0)
      throw Error("invalid manifest bounds "+n.id);
    const o=n.obj;
    if(("obj" in n)!==("geo" in n||"fac" in n)||
       ("obj" in n && (o?.file!=="o/"+n.id+".o3i.br"||!sha(o.sha256)||!sha(o.root)||
        !objectSize(o.raw)||!objectSize(o.bytes))))
      throw Error("invalid manifest object "+n.id);
    if((n.file||n.pack)?!sha(n.sha256):!o)throw Error("invalid manifest tile "+n.id);
    const cell=m.cell_m[key[0]],origin=[key[1]*cell,key[2]*cell,0];
    for(const part of ["fac","geo"])if(part in n){
      const p=n[part];
      if(!same(p?.origin,origin)||
         "file" in p||"root" in p||(part==="fac"&&n.lvl!==2))throw Error("invalid manifest part "+n.id);
    }
    n.key=key;
    if(o)n.objectURL="objects/"+o.sha256.slice(0,2)+"/"+o.sha256+".o3i.br";
  }
  for(const n of index.nodes){
    const [level,x,y]=n.key;
    if(!level){roots.push(n.id);continue;}
    const parent=children.get([level-1,Math.floor(x/4),Math.floor(y/4)].join("_"));
    if(!parent)throw Error("missing manifest parent "+n.id);
    parent.push(n.id);
  }
  if(!same(index.roots,roots)||index.nodes.some(n=>!same(n.children,children.get(n.id))))
    throw Error("invalid manifest hierarchy");
}

// O3I v0.1. ABI 4 knows the level but has no x/y arguments. Check every
// entry before decode, including unknown noncritical chunks.
// The core still authenticates the table and payloads.
export function checkPlacement(msg,frame){
  // Unpinned codec probes have no placement. A pinned pool requires both
  // fields on every job, including layout retries.
  if(frame===undefined&&msg.frame===undefined&&msg.key===undefined)return;
  if(!framePin(frame)||msg.frame!==frame)throw Error("tile frame mismatch");
  if(!sha(msg.root))throw Error("invalid expected tile root");
  if(!validKey(msg.key))throw Error("invalid expected tile key");
  const [level,x,y]=msg.key,v=new DataView(msg.buf);
  if(v.byteLength<64)throw Error("truncated tile header");
  const count=v.getUint32(16,true);
  if(!count||64+count*64>v.byteLength)throw Error("invalid tile chunk table");
  for(let i=0;i<count;i++){
    const p=64+i*64;
    if(v.getUint8(p+8)!==level||v.getInt32(p+12,true)!==x||v.getInt32(p+16,true)!==y)
      throw Error("chunk key mismatch for "+msg.key.join("_"));
  }
}

// ABI 4, classic and baked layouts. No DOM dependencies.
export const READER_ABI=4;
export class CoreError extends Error {
  constructor(code, stage, chunk = "", offset = 0) {
    super("reader core " + stage + " (" + code + ")");
    Object.assign(this, {code, stage, chunk, offset});
  }
}
export function instantiate(module) {
  function fresh(){
    const e=new WebAssembly.Instance(module).exports;
    if(e.o3e_abi_version?.()!==READER_ABI) throw new CoreError(601,"abi");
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
      v.setUint16(0,READER_ABI,true); v.setUint8(3,level); v.setUint16(4,(opts.noFacades?2:0)|(origin?1:0)|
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
  check(h.abi===READER_ABI,"abi");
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
