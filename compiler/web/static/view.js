// open3dearth view look (WEB-1): renderer settings, sun, sky, environment and material binding shared by the browser reader.
// Same three.js r147 and the same look settings as the editor preview (compiler/ops/ui/static/editor3d.js: sRGB output, ACES filmic
// tone mapping, PCF soft shadows, neutral sun profile, the tiny sky-to-ground environment of makeEnv) and the VIEW-1 viewer
// (tools/beamng/web_view.py: sky dome, hemisphere fill, DirectX-green normal maps, polygon offset for road paint).
// The editor still carries its own copy; moving it onto this file is a later step (it is being edited by another lane).
// No network, no storage: the host page passes in everything it needs.
(function(G){
'use strict';
const V=G.O3E_VIEW={};
V.look={exposure:0.9,fog:0.00045};

V.renderer=function(host){
  const r=new THREE.WebGLRenderer({antialias:true,powerPreference:'high-performance'});
  r.setPixelRatio(Math.min(G.devicePixelRatio||1,1.5));r.setSize(host.clientWidth,host.clientHeight);
  r.outputEncoding=THREE.sRGBEncoding;r.toneMapping=THREE.ACESFilmicToneMapping;r.toneMappingExposure=V.look.exposure;
  r.shadowMap.enabled=true;r.shadowMap.type=THREE.PCFSoftShadowMap;r.shadowMap.autoUpdate=false;
  host.appendChild(r.domElement);return r;};

// compass azimuth (0 = north, clockwise) and elevation in degrees -> unit vector in three axes (x east, y up, z south)
V.sunDir=function(azDeg,elDeg){const az=azDeg*Math.PI/180,el=elDeg*Math.PI/180;
  return new THREE.Vector3(Math.sin(az)*Math.cos(el),Math.sin(el),-Math.cos(az)*Math.cos(el)).normalize();};

V.makeEnv=function(){   // tiny sky-to-ground gradient (editor makeEnv): metallic entries are not black (display only)
  const faces=[];for(let i=0;i<6;i++){const c=document.createElement('canvas');c.width=c.height=16;const g=c.getContext('2d');
    const gr=g.createLinearGradient(0,0,0,16);gr.addColorStop(0,i===2?'#e8f0f6':i===3?'#7a7466':'#cfdde8');gr.addColorStop(1,i===2?'#e8f0f6':i===3?'#7a7466':'#8a8478');g.fillStyle=gr;g.fillRect(0,0,16,16);faces.push(c);}
  const t=new THREE.CubeTexture(faces);t.encoding=THREE.sRGBEncoding;t.needsUpdate=true;return t;};

V.scene=function(sun){
  const scene=new THREE.Scene();scene.fog=new THREE.FogExp2(0xb9cadb,V.look.fog);
  const dir=V.sunDir(sun.azimuth_deg,sun.elevation_deg);
  scene.add(new THREE.HemisphereLight(0xcfe0f5,0x8a7d6c,0.95));
  const light=new THREE.DirectionalLight(0xfff0dc,1.9);light.castShadow=true;
  light.shadow.mapSize.set(2048,2048);scene.add(light,light.target);
  const sky=new THREE.Mesh(new THREE.SphereGeometry(4000,32,16),new THREE.ShaderMaterial({
    side:THREE.BackSide,depthWrite:false,fog:false,uniforms:{sunDir:{value:dir}},
    vertexShader:'varying vec3 d; void main(){ d=position; vec4 p=projectionMatrix*modelViewMatrix*vec4(position,1.0); gl_Position=p.xyww; }',
    fragmentShader:'uniform vec3 sunDir; varying vec3 d; void main(){ vec3 v=normalize(d); float h=max(v.y,0.0);'+
     'vec3 c=mix(vec3(0.76,0.83,0.89),vec3(0.30,0.52,0.82),pow(h,0.5)); float s=max(dot(v,sunDir),0.0);'+
     'c+=vec3(1.0,0.92,0.76)*(0.20*pow(s,24.0)+step(0.9998,s)); gl_FragColor=vec4(c,1.0); }'}));
  sky.frustumCulled=false;sky.renderOrder=-1;scene.add(sky);
  scene.environment=V.makeEnv();
  return {scene:scene,sun:light,sunDir:dir,sky:sky};};

// shadow box follows the orbit target: fine near the ground, wide from above
V.placeShadow=function(L,target,half){const s=L.sun.shadow.camera;
  L.sun.position.copy(target).addScaledVector(L.sunDir,1500);L.sun.target.position.copy(target);L.sun.target.updateMatrixWorld();
  s.left=s.bottom=-half;s.right=s.top=half;s.near=500;s.far=2600;s.updateProjectionMatrix();
  L.sun.shadow.normalBias=Math.max(0.05,2*half/2048*1.5);L.sun.shadow.bias=-0.0002*half/90;};

// one library record -> a three material; textures come from `tex(url, srgb)` (the host caches them by URL)
V.material=function(name,r,tex){
  const m=new THREE.MeshStandardMaterial({roughness:r.roughness,metalness:r.metalness,
    side:r.double?THREE.DoubleSide:THREE.FrontSide,alphaTest:r.alpha_test||0,flatShading:!!r.flat});
  m.name=name;m.color.setRGB(r.color[0],r.color[1],r.color[2]);
  const M=r.maps||{};
  if(M.map)m.map=tex(M.map,true);
  if(M.normalMap){m.normalMap=tex(M.normalMap,false);m.normalScale.set(1,-1);}   // package textures: DirectX green
  if(M.roughnessMap)m.roughnessMap=tex(M.roughnessMap,false);
  if(M.aoMap)m.aoMap=tex(M.aoMap,false);
  if(r.emissive){m.emissive.copy(m.color);m.emissiveIntensity=0.5;}
  if(r.overlay){m.polygonOffset=true;m.polygonOffsetFactor=-1;m.polygonOffsetUnits=-4;}
  else if(r.under){m.polygonOffset=true;m.polygonOffsetFactor=1;m.polygonOffsetUnits=4;}   // public-base ground yields to the look
  m.shadowSide=THREE.DoubleSide;return m;};
})(typeof window!=='undefined'?window:globalThis);
