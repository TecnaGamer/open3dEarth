"""DEDUCED. Lossless conversion of the three bottom-up WebGL readbacks for review."""
import base64
import json
from pathlib import Path
import struct
import sys
import zlib


def chunk(name, data):
    return struct.pack('>I', len(data)) + name + data + struct.pack('>I', zlib.crc32(name + data))


def extract(raw, out):
    out.mkdir()
    for arm in ('classic', 'bake'):
        result = json.loads((raw / f'r24d_pixel_{arm}.json').read_bytes())
        if result['errors'] or len(result['shots']) != 3 or len(result['views']) != 3:
            raise ValueError('invalid capture')
        for i, view in enumerate(('overview', 'east', 'marking')):
            w, h = (result['views'][i][k] for k in ('w', 'h'))
            rgba = base64.b64decode(result['shots'][i], validate=True)
            if not 0 < w <= 8192 or not 0 < h <= 8192 or len(rgba) != w*h*4:
                raise ValueError('invalid RGBA')
            rows = b''.join(b'\0' + rgba[j*w*4:(j+1)*w*4] for j in reversed(range(h)))
            png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                   + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))
            (out / f'{view}-{arm}.png').write_bytes(png)


if __name__ == '__main__':
    extract(*map(Path, sys.argv[1:]))
