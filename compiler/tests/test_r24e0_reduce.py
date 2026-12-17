"""DEDUCED — offline controls for the production E reducer. No browser."""
from pathlib import Path
import subprocess

TOOLS = Path(__file__).resolve().parents[2] / 'research/places/r2/tools'


def node(script):
    subprocess.run(['node', '--input-type=module', '-e', """
import assert from 'node:assert/strict';
import * as E from './analyse_r24e0.mjs';
const black=Buffer.alloc(16*16*4);
const changed=(n,d)=>{const b=Buffer.from(black);for(let i=0;i<n;i++)b[4*i]=d;return b};
const check=(b=black,r=black,p=b,a=black)=>E.pixels({classic:a,repeat:r,perDraw:p,bake:b},16,16);
""" + script], cwd=TOOLS, check=True)


def test_pixels():
    node("""
assert(check().pass);
assert(!check(black,changed(1,1)).rule1);
assert(!check(black,black,changed(1,1)).rule1);
assert(check(changed(1,16)).pass);
const interior=Buffer.from(black);interior[4*136+3]=17;
assert(!check(interior).rule2);
assert.equal(check(interior).histogram[17],1);
assert(check(changed(63,5)).pass);
assert(check(changed(64,4)).pass);
assert(!check(changed(64,5)).rule2);
assert.throws(()=>check(Buffer.alloc(1)));
const base=Buffer.alloc(64*64*4);
for(const noise of [0,1]){
  const bake=Buffer.alloc(base.length,noise);
  for(let y=24;y<40;y++)for(let x=24;x<40;x++)bake[4*(64*y+x)]=16;
  const result=E.pixels({classic:base,repeat:base,perDraw:bake,bake},64,64);
  assert(!result.rule2,'delta-16 block diluted by noise '+noise);
}
const mixed=changed(64,5);mixed[0]=1;
assert(!check(mixed).rule2,'preserve mixed-component mean gate');
""")


def test_edge_band_and_diagonal_patch():
    node("""
const a=Buffer.from(black);
for(let i=0;i<256;i++)if(i%16>=8)a[4*i]=17;
function at(x){const b=Buffer.from(a);b[4*(128+x)]=90;return check(b,a,b,a)}
assert(at(5).pass);assert(!at(4).pass);
const b=Buffer.from(black);
for(let i=0;i<32;i++){b[4*(Math.floor(i/8)*16+i%8)]=5;b[4*(72+Math.floor(i/8)*16+i%8)]=5}
assert(!check(b).pass);
""")


def test_timing():
    node("""
const row=(render,calls=1000)=>({render,calls,triangles:7});
const a=Array(100).fill(row(1)),b=Array(100).fill(row(1.5));
assert(E.timing(a,b,true).pass);
const high=E.timing(a,a.map(()=>row(1,1001)),true);
assert(!high.T2&&high.T1&&high.pass);
assert.equal(E.timing(a,b,false).T2,null);
assert(!E.timing(a,a.map(()=>row(1.6)),true).T1);
b.fill(row(2),94);assert(E.timing(a,b,true).T1);
b.fill(row(2.1),94);assert(!E.timing(a,b,true).T1);
b[0]=row(1,1001);assert(!E.timing(a,b,true).T2);
assert.throws(()=>E.timing([],[],true));
assert.throws(()=>E.timing(a,b.slice(1),true));
""")


def test_hash_and_plan():
    node("""
import {readFileSync} from 'node:fs';
const p=readFileSync('../results_r24e0/plan_r24e0.json');
const entries=E.checkedPlan(p);
assert.equal(entries.length,40);
assert(entries.reduce((s,x)=>s+x.timeout,0)+entries[0].timeout+entries[38].timeout<=35*60);
const wrong=structuredClone(entries);wrong[33].rep=2;
assert.throws(()=>E.validateEntries(wrong),/same rep/);
assert.throws(()=>E.validateEntries(entries.slice(1)),/inventory/);
assert.equal(entries.filter(x=>x.step==='B').length,32);
assert.equal(entries.filter(x=>x.mode==='stream').map(x=>x.arm).join(), 'classic,bake,classic,bake,classic,bake');
assert.throws(()=>E.checkedPlan(Buffer.concat([p,Buffer.from(' ')])),/hash/);
""")


def test_png_rows():
    node("""
import {inflateSync} from 'node:zlib';
const pair=[Buffer.from([1,2,3,4,5,6,7,8]),Buffer.from([9,10,11,12,13,14,15,16])];
const png=E.png(pair,1,2,0,2);
assert.deepEqual([...inflateSync(png.subarray(41,41+png.readUInt32BE(33)))],
 [0,5,6,7,8,13,14,15,16,0,1,2,3,4,9,10,11,12]);
assert.equal(png.readUInt32BE(16),2);
assert.equal(png.readUInt32BE(20),2);
""")


def test_dense_timing_and_unmatched_ceiling():
    node("""
const shown=Array.from({length:8},(_,i)=>({key:i+'/2/1',groups:99,charged:4}));
const visible=shown.map((_,i)=>String(i));
const run=[0,1,2].map(distance=>({distance,calls:100,triangles:20,render:1,visible}));
const a={shown,run},b=structuredClone(a);
b.run.push({...run[0],distance:3,calls:1001});
const summary=E.streetPair(a,b);
assert(!summary.T2&&summary.pass&&summary.T1);
assert.equal(summary.n,3);
assert.equal(summary.classic.calls.max,100);
assert.equal(summary.bake.calls.max,1001);
b.run[3].masked=true;
b.run[0].visible=[];
b.run[1].render=b.run[2].render=1.6;
assert(!E.streetPair(a,b).T1);
b.run[1].visible=b.run[2].visible=visible.slice(1);
assert.throws(()=>E.streetPair(a,b),/dense steady coverage/);
""")


def test_hotspots_and_counts():
    node("""
const a=Buffer.alloc(64*64*4),b=Buffer.alloc(a.length,1);
for(let i=0;i<64;i++)b[4*i]=5;
b[4*(64*54+41)]=255;
const r=E.pixels({classic:a,repeat:a,perDraw:b,bake:b},64,64);
assert.deepEqual(r.peak,{x:41,y:9,delta:255});
assert.equal(r.aboveFour.patches,1);
assert.equal(r.patches,0);
assert.equal(r.aboveFour.components,2);
assert.equal(r.components,1);
assert.throws(()=>E.verdict([],[],[]),/coverage/);
""")


def test_amended_verdict_and_stability():
    node("""
const B=Array.from({length:8},()=>({pass:true,stable:true}));
const street=Array.from({length:3},()=>({T1:true,T2:false}));
const fixed=Array.from({length:7},()=>({T1:true,T2:true}));
const r=E.verdict(B,street,fixed);
assert(r.Bnumeric&&r.Cnumeric&&r.T1.gate&&!r.T2.gate&&!r.T2.pass);
assert.equal(r.T2.label,'T2 (ESTIMATE, predicted FAIL; classic baseline also exceeds it)');
street[0].T1=false;B[6].stable=false;
assert(!E.verdict(B,street,fixed).Cnumeric);
assert(!E.verdict(B,street,fixed).Bnumeric);
for(const args of [[[],street,fixed],[B,[],fixed],[B,street,[]]])
  assert.throws(()=>E.verdict(...args),/coverage/);
""")


def test_targeted_recrop():
    node("""
const pair=[Buffer.alloc(16*16*4),Buffer.alloc(16*16*4)];
pair[1][4*15]=255;
const png=E.focus(pair,16,16,15,15,4);
assert.equal(png.readUInt32BE(16),8);
assert.equal(png.readUInt32BE(20),4);
assert.throws(()=>E.focus(pair,16,16,-1,2,4));
""")


def test_dry_accepts_negative_zero_in_plan():
    """LOCAL-MEASURED regression: the plan holds a -0 target; the driver echo holds 0; the dry check must
    accept that and still reject a real change. Uses the real Windows dry evidence kept in the data root."""
    import os
    import pytest
    ev = Path(os.path.expanduser('~/open3dearth-data/r2/r24e0_dry_evidence'))
    if not (ev / 'dry_r24e0__done.json').exists():
        pytest.skip('dry evidence not in the data root')
    node("""
import {readFileSync,readdirSync} from 'node:fs';
const ev=process.env.HOME+'/open3dearth-data/r2/r24e0_dry_evidence';
const plan=readFileSync('../results_r24e0/plan_r24e0.json');
const entries=E.checkedPlan(plan);
const hasNegZero=e=>JSON.stringify(e.views||[],(k,v)=>Object.is(v,-0)?'NZ':v).includes('"NZ"');
assert(entries.some(hasNegZero));
const read=id=>JSON.parse(readFileSync(ev+'/'+id+'.json','utf8'));
E.dryRun(entries,read);
const bad=id=>{const r=read(id);if(r.entry&&r.entry.views)r.entry.views[0].eye[0]+=1e-6;return r};
assert.throws(()=>E.dryRun(entries,bad),/entry/);
""")
