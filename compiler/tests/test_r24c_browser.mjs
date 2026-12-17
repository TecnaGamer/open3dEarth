// Injected into the reader closure on an isolated test site. Drive the real
// queues to completion before taking software GL samples, with no selection churn.
const digests=[];
const buildChunk=chunkBuild;
chunkBuild=function(job){
  if(job.ci===0)digests.push(crypto.subtle.digest('SHA-256',job.m.blob)
    .then(bytes=>[job.n.id,...new Uint8Array(bytes)]));
  return buildChunk(job);
};
async function oracle(){
  const pause=()=>new Promise(ok=>requestAnimationFrame(ok));
  for(const flag of ['core','bake','warmup','fix']){
    if(Q.getAll(flag).length!==1)throw Error('missing or duplicate reader flag '+flag);
  }
  await start();
  if(S.errors.length)throw Error(S.errors.join());
  for(const n of index.nodes){
    await load(n);
    while(n.state==='warm'){
      frameNo++;if(texQ.length)texStep();if(warmQ.length)warmStep();waitStep();await pause();
    }
    if(n.state!=='ready')throw Error(n.id+' '+n.state);
  }
  while(!texIdle()){if(texQ.length)texStep();await pause();}
  const gl=renderer.getContext(),shots=[],checks=[],views=[];
  function draw(){
    Lk.sky.position.copy(cam.position);renderer.shadowMap.needsUpdate=true;
    renderer.render(Lk.scene,cam);
    const {calls,triangles}=renderer.info.render;
    checks.push({calls,triangles,error:gl.getError()});
  }
  for(const n of index.nodes)n.obj.visible=true;
  root.traverse(x=>{if(x.isMesh)x.frustumCulled=false;});
  draw();
  root.traverse(x=>{if(x.isMesh)x.frustumCulled=true;});
  for(const n of index.nodes)n.obj.visible=n.lvl===2;
  let mark;
  root.traverseVisible(x=>{
    if(mark||!x.isMesh)return;
    const i=[].concat(x.material).findIndex(m=>m.name.includes('marking'));
    if(i<0)return;
    const g=x.geometry,j=g.groups.length?g.groups[i].start:g.drawRange.start;
    mark=new THREE.Triangle().setFromAttributeAndIndices(g.attributes.position,...g.index.array.slice(j,j+3))
      .getMidpoint(new THREE.Vector3()).applyMatrix4(x.matrixWorld);
  });
  if(!mark)throw Error('no marking');
  // Both layouts use the same camera, including the close-up.
  const target=mark.round();
  for(const [eye,look] of [...index.views.slice(0,2).map(v=>[L(v.eye),L(v.target)]),
    [target.clone().add(new THREE.Vector3(2,8,5)),target]]){
    cam.position.copy(eye);cam.lookAt(look);cam.updateMatrixWorld();draw();
    const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight,rgba=new Uint8Array(w*h*4);
    views.push({w,h,world:cam.matrixWorld.toArray(),projection:cam.projectionMatrix.toArray()});
    gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,rgba);
    if(gl.getError())throw Error('readPixels');
    let bytes='';
    for(let i=0;i<rgba.length;i+=16384)bytes+=String.fromCharCode(...rgba.subarray(i,i+16384));
    shots.push(btoa(bytes));
  }
  const picks=[[0,0],[-.25,0],[.25,0],[0,.25],[0,-.25]].map(p=>S.pickAt(...p));
  return {shots,views,digests:await Promise.all(digests),checks,picks,core:S.core,errors:[...S.errors,...window.browserErrors]};
}
oracle().catch(e=>({errors:[String(e)]})).then(data=>fetch('/__sink/result',
  {method:'POST',body:JSON.stringify(data)}));
