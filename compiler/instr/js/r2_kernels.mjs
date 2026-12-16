import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fixture, javascript } from "./bench_kernels.mjs";

const [, , path, id, check] = process.argv;
const k = Number(id), a = fixture(k);
const bytes = new Uint8Array(a.buffer, a.byteOffset, a.byteLength);
if (!check) process.stdout.write(bytes);
else {
  const { instance: { exports: e } } = await WebAssembly.instantiate(readFileSync(path));
  new Uint8Array(e.memory.buffer, e.arena(), bytes.length).set(bytes);
  e.run(k, bytes.length);
  const js = javascript(k, a);
  js.run();
  const expected = Buffer.from(js.out.buffer);
  assert.deepEqual(Buffer.from(e.memory.buffer, e.output(), expected.length), expected);
  assert.deepEqual(readFileSync(0), expected);
}
