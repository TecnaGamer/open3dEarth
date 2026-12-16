// Cargo runner for Rust libtest binaries built for wasm32-unknown-unknown.
import { readFileSync } from "node:fs";
const { instance } = await WebAssembly.instantiate(readFileSync(process.argv[2]));
process.exitCode = instance.exports.main(0, 0);
