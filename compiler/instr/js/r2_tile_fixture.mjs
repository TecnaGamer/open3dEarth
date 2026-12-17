// Reseal synthetic O3I objects so each fault reaches its intended layer.
import {crc32} from "./o3i_read.mjs";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
const hash=b=>createHash("sha256").update(b).digest();
const geo=readFileSync(new URL("../../../native/o3e-reader/tests/fixtures/recent.geo2",import.meta.url));
export function object(parts,coLocated=false){
  const end=64+64*parts.length;
  const b=Buffer.alloc(parts.reduce((n,[,body])=>Math.ceil(n/8)*8+body.length,end));
  b.set([137,79,51,73,13,10,26,10]);b[10]=1;
  b.writeUInt32LE(parts.length,16);b.writeBigUInt64LE(BigInt(b.length),24);
  let p=end;
  for(const [i,[tag,body]] of parts.entries()){
    p=Math.ceil(p/8)*8;
    const o=64+64*i;
    b.write(tag,o);b.writeUInt32LE(coLocated?0:i,o+12);
    b.writeUInt32LE(crc32([body]),o+20);
    b.writeUInt32LE(p,o+24);b.writeUInt32LE(body.length,o+32);b.writeUInt32LE(body.length,o+40);
    hash(body).copy(b,o+48,0,16);b.set(body,p);p+=body.length;
  }
  const table=Buffer.from(b.subarray(64,end));
  for(let i=0;i<table.length;i+=64)table.fill(0,i+20,i+40);
  hash(table).copy(b,32);
  b.writeUInt32LE(crc32([b.subarray(0,20),b.subarray(24,end)]),20);
  return {buf:b.buffer,root:b.toString("hex",32,64)};
}
export const geometry=(g=geo,m=Buffer.from('["x"]'))=>object([["GEO2",g],["GMAT",m]]);

// Test only. Caller validates with readBlob before restoring the ABI 4
// pre-FEAT bytes for historical pins. No geometry or offsets are rewritten.
export function withoutFeatures(blob){
  const b=Buffer.from(new Uint8Array(blob)),end=b.readUInt32LE(60);
  if(!end)return b;
  b.writeUInt32LE(end,8);b.writeUInt32LE(0,60);
  for(let a=b.readUInt32LE(48);a<b.readUInt32LE(52);a+=88){
    b.writeUInt32LE(0,a+28);b.writeUInt32LE(0,a+76);
  }
  return b.subarray(0,end);
}
