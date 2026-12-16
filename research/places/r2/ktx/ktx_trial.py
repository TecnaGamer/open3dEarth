#!/usr/bin/env python3
"""R2-KTX: offline KTX2 / Basis Universal trial on the Fells Point reader textures (MEASUREMENT, no GPU, no network).

Run (single core, lowest priority; the PC is shared):
  OMP_NUM_THREADS=1 nice -n 19 taskset -c 15 <data>/envs/py/bin/python -I ktx_trial.py [--all]

Inputs : <data>/instr5/site (materials.json of the latest fellspoint build, tiles o/*.o3i.br, materials/*.webp)
Tool   : KTX-Software v4.4.2 prebuilt `ktx` (create / extract / transcode) and `ktx2check`; nothing else from it.
Scratch: <data>/r2/ktx_trial/ (PNG sources, .ktx2 files, decoded PNGs)
Outputs: research/places/r2/ktx/{census.json, results.csv, summary.json}

Reference image for every metric = the decoded WebP (what the reader uploads today as RGBA8), not the
ambientCG master. Metrics are computed on 8-bit RGB as stored (sRGB-encoded for colour maps, linear data for the rest).
"""
import csv, json, math, os, re, resource, shutil, struct, subprocess, sys, time
import numpy as np
from PIL import Image

DATA = '/home/tecnagamer/open3dearth-data'
SITE = DATA + '/instr5/site'
SCR = DATA + '/r2/ktx_trial'
OUT = os.path.dirname(os.path.abspath(__file__))
KTXD = DATA + '/tools/ktx-4.4.2/x/KTX-Software-4.4.2-Linux-x86_64'
KTX, KCHK = KTXD + '/bin/ktx', KTXD + '/bin/ktx2check'
ENV = dict(os.environ, LD_LIBRARY_PATH=KTXD + '/lib', OMP_NUM_THREADS='1')
PRE = ['nice', '-n', '19', 'taskset', '-c', '15']
MEM_LIMIT = 8 << 30          # abort anything of ours above 8 GB (RLIMIT_AS on every child)

def _limit():
    resource.setrlimit(resource.RLIMIT_AS, (MEM_LIMIT, MEM_LIMIT))

def run(args):
    """Run one tool call; return (wall s, child cpu s). Raises on failure."""
    r0 = resource.getrusage(resource.RUSAGE_CHILDREN); t0 = time.perf_counter()
    p = subprocess.run(PRE + args, env=ENV, capture_output=True, text=True, preexec_fn=_limit)
    wall = time.perf_counter() - t0; r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    if p.returncode != 0:
        raise RuntimeError('%s -> rc %d\n%s\n%s' % (' '.join(args[:3]), p.returncode, p.stdout[-800:], p.stderr[-800:]))
    return wall, (r1.ru_utime - r0.ru_utime) + (r1.ru_stime - r0.ru_stime)

# ---------------------------------------------------------------- which textures do the 33 Fells objects reference
def build_dir():
    area = SITE + '/tiles/fellspoint'
    return area + '/' + json.load(open(area + '/latest.json'))['build']

def referenced():
    """Material names found in the decompressed .o3i objects (JSON name arrays and the FMAT facade palette, where names
    are concatenated: longest library-name prefix of each 'o3e_' token). DEDUCED: the FMAT palette lists the candidate
    materials of a tile, so this is an upper bound on what the reader draws (it is what the reader may fetch)."""
    b = build_dir(); lib = json.load(open(b + '/materials.json'))
    names = sorted(lib, key=len, reverse=True); used = set(); nobj = 0
    for f in sorted(os.listdir(b + '/o')):
        raw = subprocess.run(['brotli', '-dc', b + '/o/' + f], capture_output=True, check=True).stdout; nobj += 1
        for m in re.finditer(rb'o3e_[a-z0-9_]*?(?=o3e_|[^a-z0-9_]|$)', raw):
            s = m.group().decode()
            if s in lib: used.add(s); continue
            for n in names:
                if s.startswith(n): used.add(n); break
    tex = {}
    for n in sorted(used):
        for role, u in (lib[n].get('maps') or {}).items():
            tex.setdefault(u, {'role': role, 'materials': []})['materials'].append(n)
    return nobj, lib, used, tex

def mip_dims(w, h):
    out = [(w, h)]
    while w > 1 or h > 1:
        w, h = max(1, w // 2), max(1, h // 2); out.append((w, h))
    return out

def gpu_bytes(w, h, kind):
    """GPU bytes of a full mip chain. rgba8: 4 B/px; bc7/astc4x4: 16 B per 4x4 block; bc1/etc1: 8 B per block."""
    t = 0
    for (a, b) in mip_dims(w, h):
        if kind == 'rgba8': t += a * b * 4
        else: t += math.ceil(a / 4) * math.ceil(b / 4) * (16 if kind == 'bc7' else 8)
    return t

# ---------------------------------------------------------------- metrics
def gauss_win(n=11, s=1.5):
    x = np.arange(n) - n // 2; g = np.exp(-x * x / (2 * s * s)); return g / g.sum()

def _filt(a, g):
    """Separable 'valid' filter of a 2-D float array with 1-D kernel g (wrap-around: the textures repeat)."""
    k = len(g); r = k // 2
    p = np.pad(a, r, mode='wrap')
    t = sum(g[i] * p[:, i:i + a.shape[1]] for i in range(k))
    return sum(g[i] * t[i:i + a.shape[0], :] for i in range(k))

def ssim_ch(x, y, g=gauss_win()):
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mx, my = _filt(x, g), _filt(y, g)
    sxx = _filt(x * x, g) - mx * mx; syy = _filt(y * y, g) - my * my; sxy = _filt(x * y, g) - mx * my
    m = ((2 * mx * my + C1) * (2 * sxy + C2)) / ((mx * mx + my * my + C1) * (sxx + syy + C2))
    return float(m.mean())

def metrics(ref, img, role):
    a = ref[..., :3].astype(np.float64); b = img[..., :3].astype(np.float64)
    if a.shape != b.shape: raise ValueError('shape %s vs %s' % (a.shape, b.shape))
    mse = float(((a - b) ** 2).mean())
    psnr = 99.0 if mse == 0 else 10 * math.log10(255 * 255 / mse)
    ss = float(np.mean([ssim_ch(a[..., c], b[..., c]) for c in range(3)]))
    d = {'psnr': psnr, 'ssim': ss, 'maxabs': int(np.abs(a - b).max())}
    # blockiness: mean |horizontal + vertical gradient| on 4-px block seams / elsewhere; ratio encoded / reference
    def seam(z):
        y = z.mean(axis=2); gx = np.abs(np.diff(y, axis=1)); gy = np.abs(np.diff(y, axis=0))
        sx = (np.arange(gx.shape[1]) % 4) == 3; sy = (np.arange(gy.shape[0]) % 4) == 3
        on = gx[:, sx].mean() + gy[sy, :].mean(); off = gx[:, ~sx].mean() + gy[~sy, :].mean()
        return on, off
    (bo, bf), (ao, af) = seam(b), seam(a)
    # flat references (mean off-seam gradient < 0.5 level) give no meaningful ratio: reported as -1
    d['block'] = float((bo / max(bf, 1e-9)) / (ao / af)) if af >= 0.5 and ao > 0 else -1.0
    if role == 'normalMap':   # angular error, degrees (DirectX green: sign irrelevant to the angle)
        na = a / 127.5 - 1; nb = b / 127.5 - 1
        na /= np.linalg.norm(na, axis=2, keepdims=True) + 1e-9; nb /= np.linalg.norm(nb, axis=2, keepdims=True) + 1e-9
        ang = np.degrees(np.arccos(np.clip((na * nb).sum(axis=2), -1, 1)))
        d['ang_mean'] = float(ang.mean()); d['ang_p99'] = float(np.percentile(ang, 99))
    return d

# ---------------------------------------------------------------- BCn raw -> RGBA via a DDS wrapper (Pillow's BCn decoder)
def dds_decode(raw_path, w, h, kind):
    data = open(raw_path, 'rb').read()
    bs = 16 if kind == 'bc7' else 8
    need = math.ceil(w / 4) * math.ceil(h / 4) * bs
    if len(data) < need: raise ValueError('raw %s: %d < %d bytes' % (raw_path, len(data), need))
    data = data[:need]
    four = b'DX10' if kind == 'bc7' else b'DXT1'
    pf = struct.pack('<II4s5I', 32, 0x4, four, 0, 0, 0, 0, 0)
    hdr = struct.pack('<7I', 124, 0x1 | 0x2 | 0x4 | 0x1000 | 0x80000, h, w, need, 0, 0) + b'\0' * 44 + pf + \
          struct.pack('<5I', 0x1000, 0, 0, 0, 0)
    dx10 = struct.pack('<5I', 98, 3, 0, 1, 0) if kind == 'bc7' else b''
    p = raw_path + '.dds'
    with open(p, 'wb') as f: f.write(b'DDS ' + hdr + dx10 + data)
    return np.asarray(Image.open(p).convert('RGBA'))

# ---------------------------------------------------------------- sample
def pick_sample(tex):
    """Deterministic ~45: every non-brick colour map (ground, road, kerb strips, water, stone, roof, render),
    8 of the 126 tinted brick wall maps (every 16th by material name), and the data maps of representative materials."""
    S = []
    def mat_of(u): return tex[u]['materials'][0]
    colour = sorted([u for u in tex if tex[u]['role'] == 'map'], key=mat_of)
    brick = [u for u in colour if '_wall_brick_' in mat_of(u)]
    S += [u for u in colour if '_wall_brick_' not in mat_of(u) and '_wall_render_' not in mat_of(u)]
    S += [u for u in colour if mat_of(u).endswith(('render_sand_render_plaster_00', 'render_white_render_plaster_p0'))]
    S += brick[::16]
    want = {'normalMap': ['v_asphalt', 'v_soil', 'v_road_surface_sett', 'v_road_surface_brick', 'v_lib_roof_slate',
                          'brick_red_clean_00c', 'stone_sandstone_red', 'granite_curb_asphalt'],
            'roughnessMap': ['v_asphalt', 'v_road_surface_sett', 'v_soil', 'brick_red_clean_00c', 'granite_curb_asphalt'],
            'aoMap': ['v_asphalt', 'v_road_surface_sett', 'v_paving_block', 'granite_curb_asphalt']}
    for role, keys in want.items():
        for k in keys:
            c = [u for u in sorted(tex) if tex[u]['role'] == role and any(m.endswith(k) for m in tex[u]['materials'])]
            if c and c[0] not in S: S.append(c[0])
    return S

VARIANTS = [  # name, encode args (sRGB/linear format added per role), GPU target on desktop for the BCn check
    ('etc1s_q128', ['--encode', 'basis-lz', '--qlevel', '128']),
    ('etc1s_q192', ['--encode', 'basis-lz', '--qlevel', '192']),
    ('etc1s_q255', ['--encode', 'basis-lz', '--qlevel', '255']),
    ('uastc_q2_z3', ['--encode', 'uastc', '--uastc-quality', '2', '--zstd', '3']),
    ('uastc_q2_rdo_z18', ['--encode', 'uastc', '--uastc-quality', '2', '--uastc-rdo', '--zstd', '18']),
    # second pass (--extra): stronger RDO, the size / quality middle ground between ETC1S and plain UASTC
    ('uastc_q2_rdo3_z22', ['--encode', 'uastc', '--uastc-quality', '2', '--uastc-rdo', '--uastc-rdo-l', '3', '--zstd', '22']),
    ('etc1s_q255_c5', ['--encode', 'basis-lz', '--qlevel', '255', '--clevel', '5']),
]
EXTRA = ('uastc_q2_rdo3_z22', 'etc1s_q255_c5')
BCN_CHECK = {'etc1s_q192': ['bc7', 'bc1'], 'uastc_q2_z3': ['bc7']}

def main():
    os.makedirs(SCR, exist_ok=True)
    nobj, lib, used, tex = referenced()
    # ---- census of the whole referenced set
    rows = []
    for u, t in sorted(tex.items()):
        im = Image.open(SITE + '/' + u); w, h = im.size
        rows.append({'url': u, 'role': t['role'], 'w': w, 'h': h, 'bytes': os.path.getsize(SITE + '/' + u),
                     'gpu_rgba8': gpu_bytes(w, h, 'rgba8'), 'gpu_bc7': gpu_bytes(w, h, 'bc7'), 'gpu_bc1': gpu_bytes(w, h, 'bc1'),
                     'base_rgba8': w * h * 4, 'n_materials': len(t['materials']), 'material0': t['materials'][0]})
    census = {'build': os.path.basename(build_dir()), 'objects': nobj, 'materials_library': len(lib),
              'materials_referenced': len(used), 'textures_referenced': len(rows),
              'textures_in_materials_dir': len(os.listdir(SITE + '/materials')),
              'bytes_referenced': sum(r['bytes'] for r in rows),
              'bytes_materials_dir': sum(os.path.getsize(SITE + '/materials/' + f) for f in os.listdir(SITE + '/materials')),
              'pixels_level0': sum(r['w'] * r['h'] for r in rows),
              'gpu_rgba8_mips': sum(r['gpu_rgba8'] for r in rows), 'gpu_bc7_mips': sum(r['gpu_bc7'] for r in rows),
              'gpu_bc1_mips': sum(r['gpu_bc1'] for r in rows),
              'by_role': {}, 'textures': rows}
    for r in rows:
        b = census['by_role'].setdefault(r['role'], {'n': 0, 'bytes': 0, 'px': 0}); b['n'] += 1; b['bytes'] += r['bytes']; b['px'] += r['w'] * r['h']
    json.dump(census, open(OUT + '/census.json', 'w'), indent=1)
    print('census: %d objects, %d textures, %d bytes' % (nobj, len(rows), census['bytes_referenced']), flush=True)

    sample = sorted(tex) if '--all' in sys.argv else pick_sample(tex)
    if '--all' in sys.argv:
        variants = [v for v in VARIANTS if v[0] in ('etc1s_q192', 'uastc_q2_z3')]; res_path = OUT + '/results_all.csv'
    elif '--extra' in sys.argv:
        variants = [v for v in VARIANTS if v[0] in EXTRA]; res_path = OUT + '/results_extra.csv'
    else:
        variants = [v for v in VARIANTS if v[0] not in EXTRA]; res_path = OUT + '/results.csv'
    out = []; selftest = []
    for i, u in enumerate(sample):
        t = tex[u]; role = t['role']; key = os.path.basename(u)[:8]
        d = SCR + '/' + key; os.makedirs(d, exist_ok=True)
        src = d + '/src.png'; Image.open(SITE + '/' + u).convert('RGB').save(src)
        ref = np.asarray(Image.open(src).convert('RGBA')); h, w = ref.shape[:2]
        srgb = role == 'map'
        fmt = ['--format', 'R8G8B8_SRGB' if srgb else 'R8G8B8_UNORM', '--assign-tf', 'srgb' if srgb else 'linear']
        common = fmt + ['--generate-mipmap', '--mipmap-wrap', 'wrap', '--threads', '1']
        # uncompressed reference KTX2 (same mip generation): round trip must be exact; level-2 mip reference
        run([KTX, 'create'] + common + [src, d + '/raw.ktx2'])
        run([KTX, 'extract', d + '/raw.ktx2', d + '/raw_l0.png']); run([KTX, 'extract', '--level', '2', d + '/raw.ktx2', d + '/raw_l2.png'])
        rt = np.asarray(Image.open(d + '/raw_l0.png').convert('RGBA'))
        exact = bool((rt[..., :3] == ref[..., :3]).all()); selftest.append(exact)
        refl2 = np.asarray(Image.open(d + '/raw_l2.png').convert('RGBA'))
        base = {'url': u, 'key': key, 'role': role, 'material0': t['materials'][0], 'w': w, 'h': h,
                'src_bytes': os.path.getsize(SITE + '/' + u), 'raw_roundtrip_exact': exact}
        for name, enc in variants:
            k2 = d + '/' + name + '.ktx2'
            wall, cpu = run([KTX, 'create'] + common + enc + [src, k2])
            chk = subprocess.run(PRE + [KCHK, '-q', k2], env=ENV, capture_output=True, preexec_fn=_limit).returncode
            run([KTX, 'extract', '--transcode', 'rgba8', k2, d + '/' + name + '_l0.png'])
            run([KTX, 'extract', '--level', '2', '--transcode', 'rgba8', k2, d + '/' + name + '_l2.png'])
            img = np.asarray(Image.open(d + '/' + name + '_l0.png').convert('RGBA'))
            l2 = np.asarray(Image.open(d + '/' + name + '_l2.png').convert('RGBA'))
            m = metrics(ref, img, role)
            # deliberately invalid fixture: the decode against a vertically flipped reference must score far lower
            flip = metrics(ref[::-1], img, 'map')['psnr'] if name == 'etc1s_q192' else None
            r = dict(base, variant=name, ktx2_bytes=os.path.getsize(k2), enc_wall_s=round(wall, 3), enc_cpu_s=round(cpu, 3),
                     ktx2check_rc=chk, psnr_l2=round(metrics(refl2, l2, role)['psnr'], 3), flip_psnr=flip)
            r.update({kk: (round(v, 5) if isinstance(v, float) else v) for kk, v in m.items()})
            for tgt in BCN_CHECK.get(name, []):   # the desktop GPU path: transcode to BC7 / BC1 and decode those blocks
                tw, tc = run([KTX, 'transcode', '--target', tgt, k2, d + '/' + name + '_' + tgt + '.ktx2'])
                run([KTX, 'extract', '--transcode', tgt, '--raw', k2, d + '/' + name + '_' + tgt + '.raw'])
                bimg = dds_decode(d + '/' + name + '_' + tgt + '.raw', w, h, tgt)
                bm = metrics(ref, bimg, role)
                r['psnr_' + tgt] = round(bm['psnr'], 3); r['ssim_' + tgt] = round(bm['ssim'], 5)
                r['transcode_' + tgt + '_cpu_s'] = round(tc, 3)
                if role == 'normalMap': r['ang_mean_' + tgt] = round(bm['ang_mean'], 3)
                Image.fromarray(bimg).save(d + '/' + name + '_' + tgt + '_l0.png')
            out.append(r)
            print('%2d/%d %s %-10s %-17s %8d B psnr %.2f ssim %.4f enc %.2fs' % (i + 1, len(sample), key, role, name,
                  r['ktx2_bytes'], r['psnr'], r['ssim'], cpu), flush=True)
    cols = []
    for r in out:
        for k in r:
            if k not in cols: cols.append(k)
    with open(res_path, 'w', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=cols); wr.writeheader(); wr.writerows(out)
    print('selftest raw round trip exact: %d/%d' % (sum(selftest), len(selftest)))

if __name__ == '__main__':
    main()
