"""Test fixtures only. Use the compiler's existing Node runtime."""
import subprocess


def brotli(data, mode):
    script = """
      const z = require('node:zlib'), input = require('node:fs').readFileSync(0);
      const out = process.argv[1] === 'decompress' ? z.brotliDecompressSync(input) :
        z.brotliCompressSync(input, {params: {[z.constants.BROTLI_PARAM_QUALITY]: 1}});
      process.stdout.write(out);
    """
    assert mode in ("compress", "decompress")
    return subprocess.check_output(["node", "-e", script, mode], input=data)
