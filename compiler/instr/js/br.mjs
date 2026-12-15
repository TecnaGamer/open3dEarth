// INSTR-3: brotli for the Python build and scanner (Python has no brotli module here; node's zlib has it natively).
//   node br.mjs compress   <pairs.json>   [[in, out], ...]  brotli quality 11, window 2^24 (as INSTR-2 measured)
//   node br.mjs decompress <pairs.json>   [[in, out], ...]
// Prints {"ok": n}. Exit 1 on any error (a corrupt stream is an error: nothing is written for it).
import { readFileSync, writeFileSync } from "node:fs";
import zlib from "node:zlib";

const [mode, list] = process.argv.slice(2);
const pairs = JSON.parse(readFileSync(list, "utf8"));
const P = zlib.constants;
for (const [src, dst] of pairs) {
  const b = readFileSync(src);
  const out = mode === "compress"
    ? zlib.brotliCompressSync(b, { params: { [P.BROTLI_PARAM_QUALITY]: 11, [P.BROTLI_PARAM_LGWIN]: 24, [P.BROTLI_PARAM_SIZE_HINT]: b.length } })
    : mode === "decompress" ? zlib.brotliDecompressSync(b) : null;
  if (out === null) throw new Error("mode must be compress or decompress");
  writeFileSync(dst, out);
}
console.log(JSON.stringify({ ok: pairs.length }));
