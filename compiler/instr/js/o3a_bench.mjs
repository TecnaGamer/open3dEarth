// INSTR-2 entropy-stage comparison on the Fells v1 corpus (node). Prints JSON to stdout.
//   node o3a_bench.mjs <fells_v0.o3i> <chunks_v1_raw dir> [--fzstd <fzstd esm index.mjs>] [--brotlijs <brotli decompress.js>]
// Corpus: every chunk of the INSTR-1 v0 file except FACD/BLDG (stored meshes, META, ATTR) + the INSTR-2 facade chunks
// (FACD, BSHL, FMAT, IDS). Per codec: total bytes, by type, decode time (best of 3), exact round trip (O3A).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import zlib from "node:zlib";
import { readTable, payload } from "../decode.mjs";
import { encode, decode } from "./o3a.mjs";

const [v0Path, v1Dir] = process.argv.slice(2);
const opt = (k) => { const i = process.argv.indexOf(k); return i >= 0 ? process.argv[i + 1] : null; };
const corpus = [];
const only = opt("--corpus");
const v0 = only ? null : readFileSync(v0Path);
const tab = only ? { chunks: [] } : readTable(v0, new Set(["META", "ATTR", "MRDL", "MROF", "MGRD", "MMRK", "MBSB", "MBAS", "MTRE", "MFUR", "MPAV", "MWAT", "FACD", "BLDG"]));
for (const e of tab.chunks) if (e.type !== "FACD" && e.type !== "BLDG") corpus.push({ type: e.type, raw: Buffer.from(payload(v0, e)) });
const cdir = only || v1Dir;
const idx = JSON.parse(readFileSync(join(cdir, "index.json"), "utf8")), pb = readFileSync(join(cdir, "payloads.bin"));
for (const e of idx) corpus.push({ type: e.type.trim(), raw: pb.subarray(e.off, e.off + e.len) });

const Z = zlib.constants;
const codecs = {
  deflate9: { enc: (b) => zlib.deflateRawSync(b, { level: 9, memLevel: 9 }), dec: (c) => zlib.inflateRawSync(c) },
  brotli11: { enc: (b) => zlib.brotliCompressSync(b, { params: { [Z.BROTLI_PARAM_QUALITY]: 11, [Z.BROTLI_PARAM_LGWIN]: 24, [Z.BROTLI_PARAM_SIZE_HINT]: b.length } }), dec: (c) => zlib.brotliDecompressSync(c) },
  zstd19: { enc: (b) => zlib.zstdCompressSync(b, { params: { [Z.ZSTD_c_compressionLevel]: 19 } }), dec: (c) => zlib.zstdDecompressSync(c) },
  zstd22: { enc: (b) => zlib.zstdCompressSync(b, { params: { [Z.ZSTD_c_compressionLevel]: 22, [Z.ZSTD_c_windowLog]: 24 } }), dec: (c) => zlib.zstdDecompressSync(c) },
  ...(process.argv.includes("--no-o3a") ? {} : { o3a: { enc: (b, t) => encode(t, b), dec: (c, t, n) => decode(t, c, n) } }),
};
const rep = { chunks: corpus.length, raw: corpus.reduce((s, c) => s + c.raw.length, 0), codecs: {} };
let fz = null, bj = null;
if (opt("--fzstd")) fz = await import(opt("--fzstd"));
if (opt("--brotlijs")) { const m = await import(opt("--brotlijs")); bj = m.decompress || m.default; }
for (const [name, c] of Object.entries(codecs)) {
  const t0 = performance.now();
  const enc = corpus.map((x) => c.enc(x.raw, x.type));
  const tEnc = performance.now() - t0;
  let best = Infinity, ok = true;
  for (let r = 0; r < 3; r++) {
    const s = performance.now();
    enc.forEach((e, i) => { const d = c.dec(e, corpus[i].type, corpus[i].raw.length); if (r === 0 && Buffer.compare(Buffer.from(d), corpus[i].raw) !== 0) ok = false; });
    best = Math.min(best, performance.now() - s);
  }
  const by = {};
  enc.forEach((e, i) => { const t = corpus[i].type; by[t] = (by[t] || 0) + e.length; });
  rep.codecs[name] = { bytes: enc.reduce((s, e) => s + e.length, 0), roundtrip_exact: ok, encode_ms: +tEnc.toFixed(0), decode_ms_best3: +best.toFixed(1), by_type: by };
  if (name === "zstd19" && fz) {
    let b2 = Infinity;
    for (let r = 0; r < 3; r++) { const s = performance.now(); enc.forEach((e) => fz.decompress(e)); b2 = Math.min(b2, performance.now() - s); }
    rep.codecs[name].decode_ms_fzstd_js = +b2.toFixed(1);
  }
  if (name === "brotli11" && bj) {
    let b2 = Infinity;
    for (let r = 0; r < 3; r++) { const s = performance.now(); enc.forEach((e) => bj(e)); b2 = Math.min(b2, performance.now() - s); }
    rep.codecs[name].decode_ms_brotli_js = +b2.toFixed(1);
  }
}
rep.node = process.version;
console.log(JSON.stringify(rep, null, 1));
