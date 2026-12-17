// DEDUCED — injected at the L2-only point of the pinned pixel oracle.
  const frames=[], picks=[];
  for(const pose of campaign){
    const eye=L(pose.eye),look=L(pose.target);
    cam.position.copy(eye);ctl.target.copy(look);cam.lookAt(look);cam.updateMatrixWorld();
    placeShadow();draw();
    const w=gl.drawingBufferWidth,h=gl.drawingBufferHeight;
    views.push({id:pose.id,w,h,world:cam.matrixWorld.toArray(),projection:cam.projectionMatrix.toArray()});
    if(Q.has('static')){
      const rows=[];
      for(let i=0;i<300;i++){
        await pause();
        const start=performance.now();
        renderer.render(Lk.scene,cam);
        const render=performance.now()-start;
        const {calls,triangles}=renderer.info.render;
        rows.push({render,calls,triangles});
      }
      frames.push(rows);
    }else{
      const rgba=new Uint8Array(w*h*4);
      gl.readPixels(0,0,w,h,gl.RGBA,gl.UNSIGNED_BYTE,rgba);
      let bytes='';
      for(let i=0;i<rgba.length;i+=16384)bytes+=String.fromCharCode(...rgba.subarray(i,i+16384));
      shots.push(btoa(bytes));
    }
    if(gl.getError()||gl.isContextLost())throw Error('GL');
    picks.push([[0,0],[-.25,0],[.25,0],[0,.25],[0,-.25]].map(p=>S.pickAt(...p)));
  }
  return {shots,views,frames,digests:await Promise.all(digests),checks,picks,core:S.core,
    errors:[...S.errors,...window.browserErrors],gpuName:gpuName()};
