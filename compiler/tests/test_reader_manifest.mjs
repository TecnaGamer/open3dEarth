// Node only. Exercise the actual reader closure, worker message boundary and Three transforms.
import assert from 'node:assert/strict';
import {readFileSync as read} from 'node:fs';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {Worker, parentPort, workerData} from 'node:worker_threads';
import {setTimeout as delay} from 'node:timers/promises';
import {brotliDecompressSync,deflateSync} from 'node:zlib';
import * as glue from '../instr/js/core_glue.mjs';

const sha=b=>createHash('sha256').update(b).digest('hex');
const encoder=new TextEncoder();
const source=read(new URL('../web/static/reader.js',import.meta.url),'utf8')
  .replaceAll("import('./instr/core_glue.mjs')", "import('"+new URL('../instr/js/core_glue.mjs',import.meta.url)+"')");
const [site,three,wasm]=process.argv.slice(2);
const vectors=JSON.parse(read(new URL('manifest_vectors.json',import.meta.url)));

if(parentPort){
  globalThis.self={postMessage:(data,tr)=>parentPort.postMessage(data,tr)};
  globalThis.fetch=async url=>new Response(read(String(url).endsWith('.wasm')?workerData.wasm:workerData.tables));
  await import(new URL('../instr/js/'+workerData.url.split('/').pop(),import.meta.url));
  parentPort.on('message',data=>self.onmessage({data}));
}else if(!site){
  const Dummy=class {};
  Object.assign(globalThis,{window:globalThis,location:{search:'?core=0&bake=0'},THREE:new Proxy({},{get:()=>Dummy})});
  Function(source.replace('start();\n})();','window.parse=parseJSON;\n})();'))();
  const canonical=s=>glue.canonicalManifest(parse(encoder.encode(s)));
  for(const v of vectors.valid){
    const data=canonical(v.input);
    assert.deepEqual(data,encoder.encode(v.canonical));
    assert.equal(sha(data),v.manifest_sha256);
    assert.equal(sha(data).slice(0,16),v.build);
  }
  for(const s of vectors.invalid)assert.throws(()=>canonical(s),/duplicate|Unicode|number/);
  assert.throws(()=>parse(Uint8Array.of(34,255,34)));
  // The placement preflight runs independently of codec/tag recognition.
  const frame='sha256:'+'a'.repeat(64),buf=new ArrayBuffer(192),v=new DataView(buf);
  v.setUint32(16,2,true);
  const check=()=>glue.checkPlacement({key:[2,-7,-3],root:'b'.repeat(64),buf,frame},frame);
  for(const p of [64,128]){
    v.setUint8(p+8,2);v.setInt32(p+12,-7,true);v.setInt32(p+16,-3,true);
  }
  check();
  assert.throws(()=>glue.checkPlacement({frame,root:'bad',key:[2,-7,-3],buf},frame),
    {message:'invalid expected tile root'});
  assert.throws(()=>glue.checkPlacement({buf},frame),{message:'tile frame mismatch'});
  glue.checkPlacement({buf},undefined); // unpinned codec probe

  // Spy on the decoder boundary. A real decoder can infer level from the
  // first chunk, masking a worker that stops forwarding the verified key.
  let level,reply;
  const worker={postMessage:m=>reply(m)};
  const instantiate=()=>({decodeAsync:async (_obj,_root,opts)=>{
    level=opts.level;
    return new ArrayBuffer(64);
  }});
  const body=read(new URL('../instr/js/core_worker.mjs',import.meta.url),'utf8').replace(/^import .*$/gm,'');
  Function('self','instantiate','checkPlacement','CoreError',body)(
    worker,instantiate,glue.checkPlacement,glue.CoreError);
  const send=data=>new Promise(resolve=>{reply=resolve;worker.onmessage({data});});
  assert.equal((await send({type:'init',frame,core:{module:true}})).core,true);
  const result=await send({type:'tile',id:1,quant:true,key:[2,-7,-3],root:'b'.repeat(64),buf,frame});
  assert.equal(result.type,'tile');
  assert.equal(level,2);
  for(const offset of [8,12,16]){
    const p=128+offset,old=v.getUint8(p);
    v.setUint8(p,0);
    assert.throws(check,/key/);
    v.setUint8(p,old);
  }
  v.setUint32(16,3,true);
  assert.throws(check,/table/);
  console.log('canonical and key vectors passed');
}else{
  await main();
}

async function main(){
  const T=globalThis.THREE=createRequire(import.meta.url)(three);
  T.GLTFLoader=class {};
  T.OrbitControls=class{target=new T.Vector3();update(){}addEventListener(){}};
  const el={style:{},appendChild(){},addEventListener(){}};
  Object.assign(globalThis,{window:globalThis,document:{getElementById:()=>el,createElement:()=>el},
    innerWidth:800,innerHeight:600,addEventListener(){},requestAnimationFrame(){},
    O3E_VIEW:{renderer:()=>({capabilities:{isWebGL2:true},domElement:el,shadowMap:{},
      render(){},setScissorTest(){},setScissor(){}}),
      scene:()=>({scene:new T.Scene(),sky:{}}),material:name=>new T.MeshBasicMaterial({name})}});
  Object.defineProperty(globalThis,'navigator',{value:{hardwareConcurrency:2,userAgent:''}});
  const boot=source.replace('start();\n})();',`window.boot=start().then(()=>({
    load,index,loadFacades,fetchTile,warmStep,evict,root,cancel,buildQ,buildOne,stats:S
  }));
})();`);
  const area='tiles/test/',pin=JSON.parse(read(site+'/'+area+'latest.json'));
  const base=site+'/'+area+pin.build+'/',original=JSON.parse(read(base+'index.json'));
  const wall=ix=>ix.nodes.find(n=>n.fac);
  const url=o=>'objects/'+o.sha256.slice(0,2)+'/'+o.sha256+'.o3i.br';
  const workers=[];
  const close=()=>Promise.all(workers.splice(0).map(w=>w.terminate()));
  async function start({map='test',index=original,latest=pin,query='&core=1&bake=0',change,legacy=false,material,missing=false,duplicate,alter,stored,glb,assets,workerError,glueError,staleGlue}={}){
    await close();
    const dir=legacy?site+'/../legacy':site;
    const requests=[];
    for(const key of ['core','bake'])assert.ok(new URLSearchParams(query).has(key));
    globalThis.location={search:'?'+query.slice(1)+'&area='+map+'&ring=0&fix=0',href:'file:///'};
    globalThis.fetch=async (path,options)=>{
      requests.push(path);
      if(path.endsWith('latest.json'))assert.equal(options?.cache,'no-store');
      if(assets?.[path]===null)return new Response(null,{status:404});
      if(path.startsWith('instr/'))return new Response(assets?.[path]??read(dir+'/'+path));
      if(legacy){const b=read(dir+'/'+path);return new Response(path.endsWith('.br')?brotliDecompressSync(b):b);}
      if(path.endsWith('latest.json'))return Response.json(latest);
      assert.ok(path.startsWith('tiles/'+map+'/'+latest.build+'/')||path.endsWith('.br'),path);
      if(path.endsWith('index.json')){
        const text=JSON.stringify(index);
        return new Response(duplicate?'{"area":"bad",'+text.slice(1):text);
      }
      if(path.endsWith('materials.json'))return new Response(material??read(base+'materials.json'));
      if(path.endsWith('.glbz'))return new Response(glb);
      assert.ok(path.startsWith('objects/'),'legacy URL '+path);
      if(missing)return new Response(null,{status:404});
      const bytes=read(site+'/'+path);
      return new Response(stored??brotliDecompressSync(bytes));
    };
    globalThis.Worker=class {
      constructor(url){
        if(workerError)throw Error('worker construction failed');
        this.worker=new Worker(new URL(import.meta.url),{workerData:{url,wasm,tables:site+'/instr/facade_tables.json'}});
        workers.push(this.worker);
        this.worker.on('message',data=>this.onmessage({data:alter?.(data)??data}));
        this.worker.on('error',e=>this.onerror(e));
      }
      postMessage(m,tr){if(m.type==='tile')change?.(m);this.worker.postMessage(m,tr);}
      terminate(){this.worker.terminate();}
    };
    const glueImport=/import\('[^']+core_glue.mjs'\)/g;
    const code=glueError?boot.replaceAll(glueImport,"Promise.reject(Error('glue import failed'))"):
      staleGlue?boot.replaceAll(glueImport,"$&.then(g=>({...g,READER_ABI:3}))"):boot;
    Function(code)();
    return {...await window.boot,requests};
  }
  function reseal(edit){
    const index=structuredClone(original);
    edit(index);
    const manifest_sha256=sha(glue.canonicalManifest(index));
    index.build=manifest_sha256.slice(0,16);
    return {index,latest:{build:index.build,manifest_sha256}};
  }
  async function refused(opts,why){
    const {stats,requests,root}=await start(opts);
    assert.deepEqual(stats.errors,[why]);
    assert.equal(root,undefined);
    assert.ok(!requests.some(p=>p.endsWith('.br')));
  }
  async function load(opts,id='2_1_0',error){
    const api=await start(opts);
    assert.deepEqual(api.stats.errors,[]);
    const n=api.index.nodes.find(n=>n.id===id);
    await api.load(n);
    if(error){
      assert.match(api.stats.errors.join(),error);
      assert.equal(n.state,'failed');
      assert.equal(api.stats.core.tiles,0);
      assert.equal(api.stats.tilesLoaded,0);
      assert.equal(api.stats.core.fallbacks.length,error.source.includes('fallback')?1:0);
      assert.equal(api.root.children.length,0);
      if(opts.missing)assert.deepEqual(api.requests.filter(p=>p.endsWith('.br')),[url(n.ob)]);
    }else{
      assert.deepEqual(api.stats.errors,[]);
      api.warmStep();
      assert.equal(n.state,'ready');
      assert.equal(api.stats.core.on,true);
      assert.equal(api.stats.core.tiles,1);
      assert.deepEqual(api.stats.core.fallbacks,[]);
      assert.deepEqual(api.requests.filter(p=>p.endsWith('.br')),[url(n.ob)]);
    }
    return n;
  }
  try{
    const modulePath='instr/o3e_reader.wasm',tablesPath='instr/facade_tables.json';
    const module=read(site+'/'+modulePath),tables=read(site+'/'+tablesPath);
    const flip=b=>{const copy=Buffer.from(b);copy[copy.length-1]^=1;return copy;};
    const assetQuery='&core=1&bake=1';
    await new Response('').arrayBuffer(); // Initialize Node's fetch implementation before spying on WASM.
    async function unavailable(opts,pattern,expectedCompiles=0){
      let count=0;
      const compile=WebAssembly.compile,streaming=WebAssembly.compileStreaming;
      WebAssembly.compile=(...args)=>{count++;return compile(...args);};
      WebAssembly.compileStreaming=(...args)=>{count++;return streaming(...args);};
      try{
        const api=await start({...opts,query:assetQuery});
        assert.match(api.stats.core.why,/unavailable/);
        assert.match(api.stats.core.why,pattern);
        assert.match(el.textContent,pattern);
        assert.equal(api.stats.tilesShown,0);
        assert.equal(api.stats.core.tiles,0);
        assert.equal(api.stats.core.on,false);
        assert.match(api.stats.core.reason,pattern);
        assert.match(api.stats.errors.join(),/unavailable/);
        assert.equal(count,expectedCompiles);
        assert.equal(api.stats.tilesLoaded,0);
        assert.equal(api.stats.obj.tiles,0);
        assert.ok(!api.requests.some(p=>p.startsWith('objects/')));
      }finally{WebAssembly.compile=compile;WebAssembly.compileStreaming=streaming;}
    }
    await unavailable({assets:{[modulePath]:null}},/wasm 404/);
    await unavailable({assets:{[tablesPath]:null}},/tables 404/);
    await unavailable({workerError:true},/worker construction failed/,1);
    await unavailable({staleGlue:true},/glue ABI mismatch/);
    await unavailable({glueError:true},/glue import failed/);
    const engine=globalThis.WebAssembly;
    try{
      globalThis.WebAssembly=undefined;
      const api=await start({query:'&core=0&bake=0&fix=off'});
      assert.match(api.stats.core.why,/unavailable.*WebAssembly/);
      assert.match(el.textContent,/unavailable.*WebAssembly/);
      assert.deepEqual([api.stats.tilesLoaded,api.stats.tilesShown,api.stats.core.tiles],[0,0,0]);
      assert.ok(!api.requests.some(p=>p.startsWith('objects/')));
    }finally{globalThis.WebAssembly=engine;}
    await unavailable({assets:{[modulePath]:flip(module)}},/wasm digest/);
    // Valid tiny module exporting o3e_abi_version() = 3.
    const staleAbi=Buffer.from('0061736d010000000105016000017f030201000713010f'+
      '6f33655f6162695f76657273696f6e00000a0601040041030b','hex');
    assert.equal(new WebAssembly.Instance(new WebAssembly.Module(staleAbi)).exports.o3e_abi_version(),3);
    await unavailable({assets:{[modulePath]:staleAbi}},/wasm digest/);
    await unavailable({assets:{[tablesPath]:flip(tables)}},/tables digest/);
    // Geometry-only sites retain the common release inventory but have
    // no separate facade metadata. The files pin still binds the tables.
    const geometryOnly=reseal(i=>{
      i.requires=['o3e-tile-o3i@2'];
      for(const n of i.nodes)delete n.fac;
      for(const key of ['tables','tables_sha256','style','quant'])delete i.objects[key];
    });
    await load({...geometryOnly,query:assetQuery},original.nodes[0].id);
    await unavailable({...geometryOnly,assets:{[tablesPath]:flip(tables)}},/tables digest/);
    await unavailable(reseal(i=>i.objects.tables_sha256='a'.repeat(64)),/tables pin/);
    for(const name of [modulePath,tablesPath,'instr/core_glue.mjs','instr/core_worker.mjs','instr/tile_worker.mjs'])
      await unavailable(reseal(i=>delete i.objects.files[name]),/missing pin/);
    // A consistent digest is insufficient for an old ABI or rule version.
    await unavailable({...reseal(i=>i.objects.files[modulePath]=sha(staleAbi)),assets:{[modulePath]:staleAbi}},/abi/,1);
    const stale=Buffer.from(tables.toString().replace('o3e-facade@1','o3e-facade@2'));
    assert.notDeepEqual(tables,stale);
    await unavailable({...reseal(i=>i.objects.files[tablesPath]=i.objects.tables_sha256=sha(stale)),
      assets:{[tablesPath]:stale}},/tables .*405/,1);
    await unavailable({alter:m=>m.type==='ready'?{...m,tablesSha256:undefined}:m},/acknowledgement/,1);
    const pointer='invalid manifest pointer',digest='manifest digest mismatch, reload needed';
    const build='manifest area, version or build mismatch, reload needed';
    const metadata='invalid format-2 manifest metadata',requirements='incorrect tile or facade frame requirements';
    await refused({latest:{build:pin.build}},'missing or downgraded format-2 manifest pointer');
    await refused({latest:{...pin,manifest_sha256:pin.build+'0'.repeat(48)}},digest);
    await refused({latest:{...pin,build:pin.build+'/'}},pointer);
    await refused({latest:{...pin,build:'f'.repeat(16)}},pointer);
    await refused({latest:{...pin,extra:1}},pointer);
    await refused({index:{...original,build:'0'.repeat(16)}},build);
    await refused({index:{...original,axes:'stale'}},digest);
    for(const edit of [n=>n.bbox[0]++,n=>n.fac.origin[0]+=512,n=>n.fac.frame[12]++,n=>n.err++]){
      const index=structuredClone(original);
      edit(wall(index));
      await refused({index},digest);
    }
    await refused({duplicate:true},'duplicate JSON key');
    await refused({material:'{}',query:'&core=0&bake=0&fix=8'},'material digest mismatch, reload needed');
    for(const edit of [
      i=>i.requires.pop(), i=>i.requires.reverse(), i=>i.requires.push(i.requires[1]),
      i=>delete wall(i).fac.frame
    ])await refused(reseal(edit),requirements);
    for(const edit of [
      i=>wall(i).lvl=1, i=>wall(i).fac.frame[0]=1, i=>wall(i).fac.frame[2]=1, i=>wall(i).fac.frame=null
    ])await refused(reseal(edit),'invalid facade frame 2_1_0');
    await refused(reseal(i=>wall(i).geo.frame=wall(i).fac.frame),'frame outside facade 2_1_0');
    for(const edit of [
      i=>delete i.objects, i=>delete i.manifest, i=>i.manifest.frame='bad', i=>i.manifest.cell_m[0]=1024,
      i=>i.manifest_sha256=pin.manifest_sha256, i=>i.objects.worker='old.mjs', i=>i.materials='other.json'
    ])await refused(reseal(edit),metadata);
    await refused(reseal(i=>i.area='other'),build);
    for(const edit of [i=>i.roots.reverse(),i=>i.nodes[0].children=[]])
      await refused(reseal(edit),'invalid manifest hierarchy');

    // Keep names, placement and links consistent except for the tested rule.
    await refused(reseal(i=>{
      wall(i).id='2_01_0';
      wall(i).obj.file='o/2_01_0.o3i.br';
      const list=i.nodes.find(n=>n.id==='1_0_0').children;
      list[list.indexOf('2_1_0')]='2_01_0';
    }),'invalid or duplicate tile key 2_01_0');
    await refused(reseal(i=>i.nodes[0].lvl=1),'invalid or duplicate tile key 0_-1_0');
    await refused(reseal(i=>{
      i.nodes.push(i.nodes[0]);
      i.roots.push(i.nodes[0].id);
    }),'invalid or duplicate tile key 0_-1_0');
    await refused(reseal(i=>{
      i.nodes.shift();
      i.roots.shift();
    }),'missing manifest parent 1_-1_0');
    for(const edit of [
      i=>wall(i).obj.file='o/2_0_0.o3i.br',i=>delete wall(i).obj.sha256,i=>wall(i).obj.root='bad'
    ])await refused(reseal(edit),'invalid manifest object 2_1_0');
    for(const edit of [i=>wall(i).geo.file='old.br',i=>wall(i).fac.root=wall(i).obj.root])
      await refused(reseal(edit),'invalid manifest part 2_1_0');
    for(const edit of [
      n=>Object.assign(n,{file:'t/test.glbz',sha256:'bad'}),
      n=>{delete n.geo;delete n.obj;}
    ])await refused(reseal(i=>edit(i.nodes[0])),'invalid manifest tile 0_-1_0');
    // Shared with the native CLI. Edit the first facade node, leaving
    // its object unfetched to exercise metadata limits independently.
    for(const [path,value,why] of vectors.profile){
      const opts=reseal(i=>{
        const keys=path.split('.'),last=keys.pop();
        let target=i;
        for(const k of keys)target=k==='node'?wall(i):target[k];
        target[last]=value;
      });
      opts.map=opts.index.area;
      if(why)await refused(opts,why.replace('{id}',wall(original).id));
      else assert.deepEqual((await start(opts)).stats.errors,[],path);
    }
    const legacy=await start({legacy:true});
    assert.deepEqual(legacy.stats.errors,[]);
    assert.ok((await legacy.loadFacades(wall(legacy.index))).meshes.length);
    assert.equal(legacy.requests.at(-1),area+legacy.index.build+'/f/2_1_0.o3i.br');
    const bytes=deflateSync('example');
    const mixed=reseal(i=>Object.assign(i.nodes[0],{file:'t/test.glbz',sha256:sha(bytes)}));
    const good=await start({...mixed,glb:bytes});
    assert.equal(Buffer.from(await good.fetchTile(good.index.nodes[0])).toString(),'example');
    const bad=await start({...mixed,glb:Buffer.concat([bytes,Buffer.of(0)])});
    await assert.rejects(bad.fetchTile(bad.index.nodes[0]),/GLB.*digest/);
    const swapped=reseal(i=>{
      const [a,b]=i.nodes;
      a.obj={...b.obj,file:a.obj.file};
    });
    for(const query of ['&core=0&bake=0','&core=1&bake=0','&core=1&bake=1']){
      await load({...swapped,query},original.nodes[0].id,/key/);
      await load({query,change:m=>m.key[2]++},undefined,/key/);
      await load({query,change:m=>delete m.key},undefined,/^tile object: invalid expected tile key$/);
      await load({query,change:m=>{delete m.key;delete m.frame;}},undefined,/^tile object: tile frame mismatch$/);
      await load({query,change:m=>m.frame='wrong'},undefined,/frame/);
      await load({query,change:m=>m.root='0'.repeat(64)},undefined,/index|begin/);
      const n=await load({query});
      const fac=[],geo=[];
      n.obj.traverse(x=>{
        if(!x.isMesh)return;
        const g=x.geometry,pos=g.attributes.position;
        for(let j=0;j<pos.count;j++){
          const v=new T.Vector3().fromBufferAttribute(pos,j).applyMatrix4(x.matrixWorld);
          (x.userData.fac?fac:geo).push(v);
        }
        if(x.userData.fac){
          const normal=new T.Vector3().fromBufferAttribute(g.attributes.normal,0).transformDirection(x.matrixWorld);
          assert.ok(Math.abs(normal.x)>0.9999);
        }
      });
      for(const p of [[170,2,-12],[170,7,-12],[170,2,-16],[170,7,-16]])
        assert.ok(fac.some(v=>v.distanceTo(new T.Vector3(...p))<0.002),JSON.stringify(fac));
      assert.ok(geo.some(v=>v.distanceTo(new T.Vector3(128,1.5,-32))<0.002));
    }
    await load({stored:Buffer.of(1,2,3)},undefined,/stored object.*digest/);
    await load(reseal(i=>wall(i).obj.raw++),undefined,/size/);
    await load({missing:true},undefined,/404/);
    await unavailable({alter:m=>m.type==='ready'?{type:'ready'}:m},/worker frame/,1);
    await load({query:'&core=1&bake=0&coreinject=1'},undefined,/inject .*901/);
    await load({alter:m=>m.type==='tile'?{type:'tile',id:m.id,geo:{meshes:[]}}:m},undefined,/refused worker fallback/);
    await load({alter:m=>m.type==='tile'?{...m,fallback:{stage:'legacy'}}:m},undefined,/refused worker fallback/);
    const api=await start(),n=wall(api.index);
    const pending=api.load(n);
    api.cancel(n);
    await pending;
    assert.equal(n.state,null);
    assert.equal(api.stats.fac.gpuBytes+api.stats.geo.gpuBytes,0);
    assert.equal(api.root.children.length,0);
    await api.load(n);
    api.evict(n);
    await api.load(n);
    assert.equal(api.root.children.length,1);
    assert.deepEqual(api.stats.errors,[]);
    const queued=await start({query:'&core=1&bake=0&sms=1'}),tile=wall(queued.index);
    const building=queued.load(tile);
    for(let k=0;k<2000&&!queued.buildQ.length&&tile.state==='loading';k++)await delay(2);
    assert.equal(queued.buildQ.length,1);
    queued.buildOne();
    assert.equal(queued.buildQ.length,1); // mixed tile, only one part built
    queued.cancel(tile);
    queued.buildOne();
    await building;
    assert.equal(tile.state,null);
    assert.equal(queued.root.children.length,0);
    assert.equal(queued.stats.geo.gpuBytes+queued.stats.fac.gpuBytes,0);
    console.log('release, digest store, swaps and rotated placement passed');
  }finally{await close();}
}
