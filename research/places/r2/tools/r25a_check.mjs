// DEDUCED — compare complete material streams, never concatenate independent part digests.
import assert from "node:assert/strict";
import {writeFileSync, renameSync} from "node:fs";
import {createHash} from "node:crypto";
import * as E from "../../../../compiler/instr/js/facade_expand.mjs";

const types = ["none","window","balcony_door","door","shop","shop_door","portal","column",
  "balconette","console","balcony","oriel","stoop","shutter","cornice","band","awning"];
// R2-5n §4. Include zeros even for classes absent from the corpus.
const parts = [
  [1,2,3,4,5], [10,11,12,13,14,15,20,21,25,26,27], [10,11,12,13,14,15,20,25,26],
  [10,11,16,17,18,20], [10,11,12,19], [10,11,12,19], [10,22,23,26],
  [24], [30], [36], [31], [32], [37], [38], [33,34,35], [39], [40],
];
const subs = {1:2, 2:2, 3:2, 10:1, 11:1, 23:4, 25:2, 27:1, 32:1, 37:1};
const census = new Map();
for (const [etype, list] of parts.entries()) for (const part of list) {
  for (let sub = 0; sub <= (subs[part] ?? 0); sub++)
    census.set([etype,part,sub].join(","), {instances:0, records:0, triangles:0, vertices:0});
}
const flags = {dentils:0, framedShop:0, framedShopDoor:0};
const counts = types.map(() => 0), arch = {windows:0, low:0, nullTransom:0, mullion:0};
let changed = 0, changedBuildings = 0, records = 0, floats = 0;
const injected = {sin: x => Math.fround(Math.sin(x)), cos: Math.cos, atan2: Math.atan2,
  hypot: Math.hypot, sqrt: Math.sqrt};

export function beginTile(tables) {
  E.setTables(tables);
}

export function compare(ref, got, where, perturb = false) {
  assert.equal(got.rejected, ref.rejected, where + " rejected");
  assert.deepEqual([...got.mats.keys()], [...ref.mats.keys()], where + " material order");
  let differences = 0;
  for (const [name, a] of ref.mats) {
    const b = got.mats.get(name);
    assert.equal(b.nv, a.nv, where + " nv");
    for (const field of ["P","N","UV","T"]) {
      const u = a[field], v = b[field];
      assert.equal(u.length, v.length, where + " " + field + " length");
      for (let j = 0; j < u.length; j++) {
        if (Object.is(u[j],v[j])) continue;
        if (perturb && field !== "T" && Number.isFinite(v[j])) differences++;
        else assert.fail(where + " " + field + "[" + j + "] " + u[j] + " vs " + v[j]);
      }
    }
  }
  return differences;
}

export function checkRecord(ref, offsets, r, where) {
  const {kind, nv, name} = r;
  const key = [r.etype,r.part,r.sub].join(",");
  // Check the entire append, including post-rename name, normal sign and actual indices.
  const d = ref.mats.get(name);
  assert(d, "unexpected tap material");
  if (!offsets.has(name)) offsets.set(name, {v:0, t:0});
  const pos = offsets.get(name);
  for (const field of ["P","N","UV"]) {
    const width = field === "UV" ? 2 : 3, a = r[field], b = d[field];
    assert(a instanceof Float64Array && a.length === width * nv);
    for (let j = 0; j < a.length; j++)
      if (!Object.is(a[j], b[pos.v * width + j])) assert.fail(where + " tap " + key + " " + field + "[" + j + "]");
  }
  if (kind) {
    for (let i = 0; i < nv; i++) assert(d.T[pos.t++] === pos.v + i);
  } else {
    for (let i = 1; i < nv - 1; i++) {
      assert(d.T[pos.t++] === pos.v && d.T[pos.t++] === pos.v+i && d.T[pos.t++] === pos.v+i+1);
    }
  }
  pos.v += nv;
}

export function building(input, ref, ordinal) {
  const where = "ordinal " + ordinal;
  compare(ref, E.expandBuilding(input), where + " off");
  const seen = new Set(), sources = new Set(), offsets = new Map();
  const walls = input.layout.walls;
  let elements = 0;
  for (const w of walls) for (const e of w.elements) {
    elements++;
    if (e.type === "cornice" && e.dentils) flags.dentils++;
    if (e.type === "shop" && e.frame) flags.framedShop++;
    if (e.type === "shop_door" && e.frame) flags.framedShopDoor++;
    if (e.type === "window" && e.arch) {
      arch.windows++;
      if (e.arch.rise < .2) arch.low++;
      if (e.frame.transom === null) arch.nullTransom++;
      if (e.frame.mullion) arch.mullion++;
    }
  }
  const on = E.expandBuilding(input, r => {
    const {kind,etype,part,sub,seg,wall,elem,nv} = r;
    const key = [etype,part,sub].join(","), row = census.get(key);
    assert(row && nv >= 3 && kind === Number(part === 4 || part === 5));
    assert(kind ? seg === 0xffffffff && nv % 3 === 0 : seg >= 0 && seg < input.segs.length);
    if (etype) assert(types[etype] === walls[wall].elements[elem].type);
    else assert(wall === 0xffffffff && elem === 0xffffffff);
    const source = etype ? wall + "/" + elem : "seg/" + seg;
    if (etype && !sources.has(source)) { counts[etype]++; sources.add(source); }
    if (!seen.has(key + "/" + source)) { row.instances++; seen.add(key + "/" + source); }
    row.records++;
    row.vertices += nv;
    row.triangles += kind ? nv / 3 : nv - 2;
    records++;
    floats += 8 * nv;

    checkRecord(ref, offsets, r, where);
  });
  compare(ref, on, where + " on");
  for (const [name,d] of ref.mats) {
    assert.equal(offsets.get(name)?.v ?? 0, d.nv, where + " vertex coverage");
    assert.equal(offsets.get(name)?.t ?? 0, d.T.length, where + " index coverage");
  }
  assert.equal(sources.size + ref.rejected, elements, where + " element coverage");
  E.setMath(injected);
  try {
    const n = compare(ref, E.expandBuilding(input), where + " injected", true);
    changed += n;
    if (n) changedBuildings++;
  } finally { E.setMath(null); }
}

export function finish(work, result) {
  assert.equal(floats, result.floats);
  assert.equal(result.rejected, 0);
  assert(changed > 0, "injected sin changed no output floats");
  let csv = "etype,part,sub,class,instances,records,triangles,vertices\n";
  for (const [key, row] of census) csv += [key, types[key.split(",")[0]], ...Object.values(row)].join(",") + "\n";
  const path = work + "/census.csv";
  writeFileSync(path + ".tmp", csv, {flag: "wx"});
  renameSync(path + ".tmp", path);
  console.log("LOCAL-MEASURED", {records, floats, changed, changedBuildings, arch, flags,
    elements: Object.fromEntries(types.slice(1).map((t,i) => [t,counts[i+1]])),
    census: createHash("sha256").update(csv).digest("hex")});
}
