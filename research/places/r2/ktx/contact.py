#!/usr/bin/env python3
"""R2-KTX contact sheets from results.csv and the decoded images in <data>/r2/ktx_trial/<key>/.

Columns: original (decoded WebP, what the reader uploads today) | ETC1S q192 -> BC7 | UASTC q2 -> BC7 |
|orig - ETC1S| x8 | |orig - UASTC| x8. The compressed columns are the desktop GPU path (Basis transcoded to BC7 by the
KTX tool, decoded by Pillow's BC7 decoder). Crops: 96 x 96 texels at the window with the largest ETC1S error, shown 2x
nearest-neighbour so block artefacts stay visible.
Run: <data>/envs/py/bin/python -I contact.py
"""
import csv, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCR = '/home/tecnagamer/open3dearth-data/r2/ktx_trial'
OUT = os.path.dirname(os.path.abspath(__file__))
C, Z, AMP = 96, 2, 8
LAB_W, HEAD_H = 230, 22

def load(p): return np.asarray(Image.open(p).convert('RGB')).astype(np.int16)

def crop_at(a, y, x):
    h, w = a.shape[:2]; c = min(C, h, w)
    return a[y:y + c, x:x + c]

def worst_window(ref, img):
    e = np.abs(ref - img).sum(axis=2).astype(np.float64); h, w = e.shape; c = min(C, h, w)
    ii = np.pad(e.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    s = ii[c:, c:] - ii[:-c, c:] - ii[c:, :-c] + ii[:-c, :-c]
    y, x = np.unravel_index(np.argmax(s[::4, ::4]), s[::4, ::4].shape)
    return y * 4, x * 4

def tile(a):
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    c = a.shape[0]; out = Image.new('RGB', (C * Z, C * Z), (40, 40, 40))
    out.paste(im.resize((a.shape[1] * Z, a.shape[0] * Z), Image.NEAREST), (0, 0))
    return out

def sheet(rows, title, path):
    font = ImageFont.load_default()
    cols = ['original (WebP today)', 'ETC1S q192 -> BC7', 'UASTC q2 -> BC7', '|orig-ETC1S| x8', '|orig-UASTC| x8']
    W = LAB_W + len(cols) * C * Z; H = HEAD_H * 2 + len(rows) * C * Z
    S = Image.new('RGB', (W, H), (255, 255, 255)); d = ImageDraw.Draw(S)
    d.text((6, 4), title, fill=(0, 0, 0), font=font)
    for j, c in enumerate(cols): d.text((LAB_W + j * C * Z + 4, HEAD_H + 4), c, fill=(0, 0, 0), font=font)
    for i, r in enumerate(rows):
        k = SCR + '/' + r['key']
        ref = load(k + '/src.png'); e = load(k + '/etc1s_q192_bc7_l0.png'); u = load(k + '/uastc_q2_z3_bc7_l0.png')
        y, x = worst_window(ref, e)
        parts = [crop_at(ref, y, x), crop_at(e, y, x), crop_at(u, y, x),
                 np.abs(crop_at(ref, y, x) - crop_at(e, y, x)) * AMP, np.abs(crop_at(ref, y, x) - crop_at(u, y, x)) * AMP]
        y0 = HEAD_H * 2 + i * C * Z
        for j, p in enumerate(parts): S.paste(tile(p), (LAB_W + j * C * Z, y0))
        mat = r['material0'].replace('o3e_v_', '').replace('lib_wall_', '')
        txt = '%s  %s\n%s\n%dx%d  crop @(%d,%d)\nETC1S q192 bc7 PSNR %.1f\n  SSIM %.3f\nUASTC bc7 PSNR %.1f\n  SSIM %.3f' % (
            r['key'], r['role'], mat[:34], int(r['w']), int(r['h']), x, y,
            float(r['psnr_bc7']), float(r['ssim_bc7']), float(r['u_psnr_bc7']), float(r['u_ssim_bc7']))
        if r['role'] == 'normalMap':
            txt += '\nmean angle err: %s / %s deg' % (r['ang_mean_bc7'], r['u_ang_mean_bc7'])
        d.multiline_text((6, y0 + 6), txt, fill=(0, 0, 0), font=font, spacing=3)
    S.save(path, optimize=True)
    return os.path.getsize(path)

def main():
    R = list(csv.DictReader(open(OUT + '/results.csv')))
    e = {r['key']: r for r in R if r['variant'] == 'etc1s_q192'}
    u = {r['key']: r for r in R if r['variant'] == 'uastc_q2_z3'}
    for k, r in e.items():
        r['u_psnr_bc7'] = u[k]['psnr_bc7']; r['u_ssim_bc7'] = u[k]['ssim_bc7']; r['u_ang_mean_bc7'] = u[k].get('ang_mean_bc7', '')
    allr = sorted(e.values(), key=lambda r: float(r['psnr_bc7']))
    sizes = {}
    sizes['sheet_worst6.png'] = sheet(allr[:6], 'R2-KTX: 6 worst textures by ETC1S q192 PSNR (BC7 path), 96x96 crop at the worst window, 2x', OUT + '/sheet_worst6.png')
    ground = ['v_asphalt', 'v_road_surface_sett', 'v_paving_block', 'v_road_surface_sidewalk', 'v_soil', 'v_road_surface_brick']
    g = [r for r in e.values() if r['role'] == 'map' and r['material0'].replace('o3e_', '') in ground]
    sizes['sheet_ground.png'] = sheet(sorted(g, key=lambda r: r['material0']), 'R2-KTX: ground / road colour maps (banding and block check)', OUT + '/sheet_ground.png')
    smooth = ['v_concrete', 'v_road_surface_boards', 'v_wf_water', 'v_lib_wall_render_sand_render_plaster_00',
              'v_lib_wall_render_white_render_plaster_p0', 'v_road_edge_granite_curb_concrete']
    s = [r for r in e.values() if r['role'] == 'map' and r['material0'].replace('o3e_', '') in smooth]
    sizes['sheet_smooth.png'] = sheet(sorted(s, key=lambda r: r['material0']), 'R2-KTX: low-detail colour maps (gradient banding check)', OUT + '/sheet_smooth.png')
    dm = [r for r in e.values() if r['role'] != 'map']
    dm = sorted(dm, key=lambda r: float(r['psnr_bc7']))
    pick = [r for r in dm if r['role'] == 'normalMap'][:3] + [r for r in dm if r['role'] == 'roughnessMap'][:2] + [r for r in dm if r['role'] == 'aoMap'][:1]
    sizes['sheet_data_maps.png'] = sheet(pick, 'R2-KTX: worst normal (3), roughness (2), AO (1) maps, linear data', OUT + '/sheet_data_maps.png')
    for k, v in sizes.items(): print(k, v)
    print('total', sum(sizes.values()))

if __name__ == '__main__':
    main()
