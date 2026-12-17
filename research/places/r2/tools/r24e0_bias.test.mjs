// DEDUCED — exercise the same decoded-position and tile-cluster screen as the corpus.
import assert from 'node:assert/strict';
import {stats, addVertex, screen, camera, projectVertices, raster, visible} from './r24e0_bias.mjs';

function fixture(shift) {
  const tiles = Array.from({length:25}, (_, i) => {
    const s = stats(), noise = (i - 12) * .00001;
    for (const x of [-.0002, .0002]) {
      addVertex(s, [0,0,0], [x + noise,0,0], [-x - noise + shift,0,0], 0);
    }
    return s;
  });
  return screen(tiles);
}
assert.deepEqual(fixture(0).flagged, []);
for (const sign of [-1,1]) {
  const r = fixture(sign * .0005);
  assert.deepEqual(r.flagged, ['bakeSource.x','bakeClassic.x']);
  assert(Math.abs(r.mean[3] - sign * .5) < 1e-10);
}

// A near wall covers the entire screen, with all three corners outside.
// A still closer reversed face and a face before the near plane cannot hide it.
const project=camera({eye:[0,0,0],target:[0,1,0]});
function triangle(depth,size,reverse=false){
  const p=[-size,-size,-depth, size,-size,-depth, 0,size,-depth];
  const total=stats();
  for(const i of [0,3,6])addVertex(total,p,p,p,i);
  return {p,c:p,b:p,origin:[0,0,0],front:new Uint8Array(3),total,index:reverse?[0,2,1]:[0,1,2]};
}
const wall=triangle(1,5),small=triangle(.8,.05),far=triangle(2,.1);
const scene=[far,wall,triangle(.6,5,true),triangle(.3,5),small];
projectVertices(scene,project,'c');
const grid=raster(scene);
assert(grid.every(h=>h && (h.d===wall || h.d===small)));
assert.equal(grid[0].d,wall);
assert(Math.abs(grid[0].depth-1)<1e-10);
assert(grid.some(h=>h.d===small));
const result=visible(scene);
assert.equal(result.frontInFrustum,6);
assert.equal(result.n,3);
assert.equal(result.draws.length,1);
