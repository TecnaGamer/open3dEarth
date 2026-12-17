// Malformed payloads never go through the JS decoder. Build each from the
// accepted bytes by changing one field and regenerating the stream directory.
import {streams} from "../instr/js/o3i_facade.mjs";
import {createHash} from "node:crypto";

const cat = (...args) => Buffer.concat(args);
function u(n) {
  const a=[];
  while (n>=128) { a.push(n%128+128); n=Math.floor(n/128); }
  return Buffer.from([...a,n]);
}
const seq = a => cat(...a.map(u));
const parts = b => streams(b).map(({t,c,s,e})=>({t,c,b:b.subarray(s,e)}));
const pack = (rows,n=rows.length) => cat(u(n),...rows.map(({t,c,b,len=b.length})=>seq([t,c,len])),...rows.map(r=>r.b));
function doc({tokens=[0], lengths=[], shapes=[], refs=[], keys=[], text=[], raw=[], columns=[]}={}) {
  const rows=[tokens,lengths,shapes,refs,keys].map((a,i)=>({t:i+1,c:a.length,b:seq(a)}));
  const words=text.map(s=>Buffer.from(s));
  rows.push({t:6,c:words.length,b:cat(seq(words.map(b=>b.length)),...words)});
  const floats=Buffer.alloc(8*raw.length);
  raw.forEach((x,i)=>floats.writeDoubleLE(x,8*i));
  rows.push({t:7,c:raw.length,b:floats});
  for (const [t,...a] of columns) rows.push({t,c:a.length,b:seq(a)});
  return pack(rows);
}
const depth = n => doc({tokens:[...Array(n).fill(6),0],lengths:Array(n).fill(1)});
const string = s => doc({tokens:[5],text:[s],columns:[[9,0]]});
const dict = (x,y) => doc({tokens:[8,1,2],shapes:[0],keys:[2,0,1],text:[x,y]});
const ref = r => doc({tokens:[6,8,7],lengths:[2],shapes:[0],keys:[0],refs:[r]});
const raw = x => doc({tokens:[4],raw:[x]});
// A key containing NUL can alias a longer path. Reuse a dictionary via
// that path one level deeper. Encoded depth alone misses the extra level.
function nestedRef(n) {
  return doc({tokens:[8,8,...Array(n).fill(6),0,8,7], lengths:Array(n).fill(1),
    shapes:[0,1,2], keys:[2,0,1,1,2,1,3], text:["a\0b","a","c","b"], refs:[0]});
}
export function hostile() {
  return [
    ["ref64",nestedRef(61)],["depth64",depth(64)],["BOM",string("\ufeffok")],["one-BOM",string("\ufeff\ufeffok")],
    ["UTF8",dict("\uffff","\u{10000}")],["ref",ref(0)],["raw",raw(-0)],
    ["column53",doc({tokens:[6,3,3,3,3],lengths:[4],columns:[[8,2**53-2,2**53-2,6,2]]})],
    ["path",doc({tokens:[8,3,8,3],shapes:[0,1],keys:[2,0,1,1,2],
      text:["a\0b","a","b"],columns:[[8,2,2]]})],
  ];
}

export function faults({fixture,table,tab,sh,fm,rec,fac,full}) {
  const out=[];
  const bad=(label,input,code)=>out.push([label,input,code]);
  const a=fixture("tie.fac"), s=fixture("tie.sh"), m=fixture("tie.fm"), ids=fixture("tie.ids");
  if (full==="reload") { bad("sha-first",tab(table,Buffer.alloc(32)),404); return out; }
  const shell=b=>sh(a,b);
  const change=(i,j,value,code,label)=>{
    const rows=parts(s), row=rows[i];
    row.b=cat(row.b.subarray(0,j),u(value),row.b.subarray(j+1));
    bad(label,shell(pack(rows)),code);
  };
  change(1,0,2,408,"segment-mismatch");
  change(0,0,2,408,"building-mismatch");
  if (!full) return out;
  change(1,1,3,402,"short-z-palette");
  change(2,2,3,402,"short-u-palette");
  change(3,0,1,402,"high-water-underflow");
  change(5,0,2,402,"bad-u-index");
  change(7,0,2,402,"bad-z-index");
  const q=parts(s);
  q[0].b=seq([1,0,0,0]);
  bad("q-zero",shell(pack(q)),402);
  for (const i of [9,10,11]) {
    const rows=parts(s);
    rows[i].c--; rows[i].b=rows[i].b.subarray(0,-1);
    bad("short-"+i,shell(pack(rows)),402);
  }
  const axes=parts(s);
  for (const i of [9,10,11]) { axes[i].c--; axes[i].b=axes[i].b.subarray(0,-1); }
  bad("short-all-axes",shell(pack(axes)),402);
  for (const n of [2**32-1,2**53-1]) {
    const code=n===2**32-1?304:302;
    for (const [i,count] of [[0,1],[1,6],[2,3]]) {
      for (let j=0;j<count;j++) change(i,j,n,code,"count-"+i+"-"+j);
    }
    for (const [label,b,wrap] of [["fac",a,fac],["fm",m,x=>fm(x,1)],["ids",ids,rec],["sh",s,shell]]) {
      bad(label+"-stream-count",wrap(pack(parts(b),n)),code);
      for (const k of ["c","len"]) for (let i=0;i<parts(b).length;i++) {
        const rows=parts(b);
        rows[i][k]=n;
        bad(label+"-"+k+i,wrap(pack(rows)),code);
      }
    }
    const list=parts(ids); list[1].b=cat(u(n),list[1].b.subarray(1));
    bad("list-count",rec(pack(list)),code);
    const shape=parts(a); shape[4].b=cat(u(n),shape[4].b.subarray(1));
    bad("shape-count",fac(pack(shape)),code);
    const text=parts(ids); text[5].b=cat(u(n),text[5].b.subarray(1));
    bad("string-length",rec(pack(text)),code);
  }
  for (const [name,b] of [["forward",ref(1)],["proto",dict("__proto__","y")],
    ["duplicate-shape",dict("x","x")],["raw-NaN",raw(NaN)],["raw-inf",raw(Infinity)],
    ["ref65",nestedRef(62)],["depth65",depth(65)],["unknown-token",doc({tokens:[25]})],
    ["shape-index",doc({tokens:[8],shapes:[1],keys:[0]})],
    ["string-index",doc({tokens:[5],text:["x"],columns:[[9,1]]})]]) bad(name,rec(b),401);
  for (const [name,b] of [["utf8",string(Buffer.of(255))],["unused",doc({tokens:[0,0]})],
    ["column-type",doc({tokens:[3],columns:[[9,0]]})],
    ["unused-column",doc({columns:[[8,0]]})],["early-end",doc({tokens:[3],columns:[[8]]})]]) bad(name,rec(b),400);
  for (const [i,code] of [411,411,411,411,411,408,411,411].entries()) bad("FMAT-"+i,fm(fixture(i+".bad"),1),code);

  const changed=Buffer.from(table); changed[0]^=1;
  bad("sha-first",tab(changed,createHash("sha256").update(table).digest()),404);
  for (const [name,edit,code=403] of [
    ["kind",t=>t.kind="wrong"],["style",t=>t.style_version="wrong",405],
    ["prefix",t=>t.const.LIB_PREFIX="é"],["empty-key",t=>t.wall_repeat[""]=[1,1]],
    ["cell",t=>t.cells.bad=[1]],["stone",t=>t.stone_boxes[0][0]="bad"],
  ]) {
    const t=JSON.parse(table); edit(t);
    bad(name,tab(Buffer.from(JSON.stringify(t))),code);
  }
  for (const token of ["1e400","123456789012345678","-01","1.","+1","1e+","NaN",
    '"\\ud800"','"\\udfff"','"\\u000g"','"a\nb"','{"a":0,"\\u0061":1}',"[1,]"]) {
    bad("json-"+token,tab(cat(Buffer.from('{"extra":'+token+','),table.subarray(1))),403);
  }
  bad("BOM",tab(cat(Buffer.from("\ufeff"),table)),403);
  bad("invalid-utf8",tab(cat(table,Buffer.of(255))),403);
  bad("trailing",tab(cat(table,Buffer.of(0))),403);

  let seed=2517;
  for (const [label,b,wrap] of [["fac",a,fac],["fm",m,x=>fm(x,1)],["ids",ids,rec],["sh",s,shell]]) {
    const rows=parts(b);
    const cuts=new Set([0,1,...streams(b).flatMap(r=>[r.s,r.e])]);
    let p=u(rows.length).length;
    for (const r of rows) for (const v of [r.t,r.c,r.b.length]) { p+=u(v).length; cuts.add(p); }
    for (const cut of cuts) if (cut<b.length) bad(label+"-section-"+cut,wrap(b.subarray(0,cut)),300);
    for (let j=0;j<1000;j++) {
      seed=(Math.imul(seed,1664525)+1013904223)>>>0;
      bad(label+"-cut-"+j,wrap(b.subarray(0,seed%b.length)),300);
    }
    bad(label+"-extend",wrap(cat(b,Buffer.of(0))),303);
    bad(label+"-noncanonical",wrap(cat(Buffer.of(128|b[0],0),b.subarray(1))),301);
    for (const [i,row] of rows.entries()) {
      const copy=parts(b);
      copy[i].t^=16;
      bad(label+"-tag-"+i,wrap(pack(copy)),label==="sh"?402:400);
      if (row.c) {
        const altered=parts(b);
        altered[i].b=cat(Buffer.of(row.b[0]|128,0),row.b.subarray(1));
        bad(label+"-noncanonical-"+i,wrap(pack(altered)),301);
      }
    }
  }
  return out;
}
