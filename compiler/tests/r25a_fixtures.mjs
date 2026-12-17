// DEDUCED from the emission rules, independently of the tap. Each family has three
// numeric layouts. One source element per fixture so sibling polygons cannot mask it.
const material = "solid_frame_white", glass = "bare_dark", rail = "rail_bars";
const frame = {material, style: "modelled"}, painted = {style: "painted"};
const trim = {material, over: .1, out: .08, h: .1};
const arch = {rise: .15}, brackets = {width: .1, spacing: 1};
const surround = {material, w: .1, out: .08, head: .15, ped: 0};
const hood = {material, out: .08, kind: "flat", rise: .25, oculus: null};
const portal = {glass, arch: {rise: .5}, ring: {material, h: .2, out: .1, n: 5},
  frame: {material, width: .1, mullions: [1.02, 2], transoms: [1, 1.75]}};
const wall_material = "brick_brown";
const zones = [{material: "brick_dark", v: [-1, 1]}, {material: "brick_grey", v: [1, 4]}];

function segment(n, d, a, b, top) {
  const point = (u, v) => [n[0]*d - n[1]*u, n[1]*d + n[0]*u, v];
  const A = point(a, -1), B = point(b, -1), C = point(b, top), D = point(a, top);
  return {n, d, src: [...A, ...B, ...C, ...A, ...C, ...D]};
}

export function fixtures(i) {
  const top = 4 + i, depth = .16 + .01*i;
  const front = segment([0,-1], 0, 0, 4, top);
  function make(e, segs = [front]) {
    const walls = segs.map(({n,d}, j) => ({plane: {n,d}, u: [-5,5], elements: j || !e ? [] : [e]}));
    return {layout: {kind: "o3e-facade-layout@1", wall_material, floors: {z0: 0}, walls}, segs};
  }
  const el = (type, extra = {}) => make({type, u: [1,3], v: [-0,2], depth, ...extra});
  const win = extra => el("window", {frame, glass, ...extra});
  const balcony = (kind, shape = "rect") => el("balcony", {material, rail: kind === "glass" ? "rail_glass" : rail, kind, shape});
  const cornice = extra => el("cornice", {material, v: [2,2.5], ...extra});
  const stoop = extra => el("stoop", {material, steps: 2, v: [0,.32], ...extra});
  const shutter = style => el("shutter", {material, style, depth: .06 + .01*i, u: [1,1.6]});
  const door = {type: "door", material, u: [1,3], v: [0,2], depth};
  const h = 3 + i;
  const cases = {
    painted: win({frame: painted}), paintedArch: win({frame: painted, arch}),
    defaults: win({sill: trim, lintel: trim}),
    mullions: win({frame: {...frame, mullions: [1.5], mullion: true, transom: .5}, lintel: {...trim, splay: .1}}),
    archLow: win({arch, frame: {...frame, transom: null}}),
    archBar: win({arch, frame: {...frame, transom: .5, mullion: true}}),
    archHigh: win({u: [1,1.86], arch: {rise: .43, trim: {material, h: .1, out: .1},
      key: {material, w: .1, h: .2, out: .1}}}),
    flatHood: win({hood}), roundHood: win({hood: {...hood, kind: "round", oculus: glass}}),
    plain: win({surround}), pediment: win({surround: {...surround, ped: .2}}),
    balconyDoor: el("balcony_door", {glass, frame}),
    door: el("door", {material}), archDoor: el("door", {material, arch}),
    doorTrim: el("door", {material, head: trim, step: trim, transom: {material, glass, h: .3}}),
    shop: el("shop", {material, frame, kick: trim}), shopDoor: el("shop_door", {material}),
    portal: el("portal", portal), portalZones: el("portal", portal),
    column: el("column", {material, u: [1,1.5], gap: depth, depth: .5 + depth, base: .2, cap: .2}),
    tie: el("balconette", {material, u: [1,2.25], v: [0,1], spacing: .5}),
    console: el("console", {material, u: [1,1.5], v: [0,1]}),
    slab: balcony("slab"), french: balcony("french"), glass: balcony("glass"), round: balcony("slab", "round"),
    steps: stoop({}), rail: stoop({rail}), panel: shutter("panel"), louvred: shutter("louvred"),
    cornice: cornice({dentils: true}), brackets: cornice({brackets}),
    dentils: cornice({brackets, dentils: true, frieze: "solid_frame_brown"}),
    band: el("band", {material, role: "string"}), awning: el("awning", {material}),
    zones: make(), soups: make(),
    ring: make(null, [front, segment([1,0],4,0,h,top), segment([0,1],h,-4,0,top), segment([-1,0],0,-h,0,top)]),
    gable: make(null, [{...front, src: front.src.slice(0,9)}]),
    noCandidate: make({...door, u: [6,7]}),
    foreign: make(door, [segment([0,-1],0,0,4,1 + i*.1), segment([0,-1],.01,0,4,top)]),
  };
  cases.painted.layout.wall_zones = zones;
  cases.portalZones.layout.wall_zones = zones;
  cases.zones.layout.wall_zones = [{...zones[0], v: [-1,0]}, {...zones[1], v: [2,top]}];
  cases.zones.layout.walls[0].spans = [{u: [0,2], material: "brick_orange"}, {u: [2,4], material: "brick_charcoal"}];
  cases.soups.restWall = front.src;
  cases.soups.restRoof = [0,0,top, 1,0,top, 1,1,top+1];
  for (const shape of ["box", "canted", "round"]) {
    for (let n = 0; n <= (shape === "box" ? 3 : 2); n++) {
      const windows = [[1.5,1.9], [.8,1.2], [.1,.5]].slice(0,n);
      cases[shape+n] = el("oriel", {shape, material: wall_material, frame: material, glass, cap: material,
        depth: .4 + i*.01, windows});
    }
  }
  return cases;
}
