#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Local software raster render layer (L2.5, image-proxy level): pixel evidence without UE or CarlaAir.

Why this layer exists
----------------
The original stack ran L1 geometric (risk_gate, five sample rays on the target bounding sphere) -> L2 dynamic
(Gazebo) -> L3 image (CarlaAir, needs a 4090). This machine can run neither Gazebo (wsl.exe is blocked) nor

But "image level" is not really about pretty UE renders: it is about **measuring occlusion with a
pixel-level visible fraction rho instead of a single-point visibility flag**. That can be built here in
pure numpy: cast pixel rays from the UAV and UGV cameras, intersect them with the occluder AABBs
    (ray-box) and with the target bounding sphere (ray-sphere), and obtain
rho = visible target pixels / target pixels that would be visible with no occluder

To stay comparable across layers this module **invents no new convention**:
  * scene / motion / camera all reuse the gd.* primitives risk_gate uses (the same rng sequence);
  * the visibility threshold is gd.VIS_THR throughout;
  * the level decision is gd._occ_level(vd, vf), argument order aligned with risk_gate line for line;
  * the out-of-frustum test uses risk_gate's loose (-8 .. W+8) bounds;
  * the feasibility gate is feasibility_gate.judge (one copy of the code for geometry, imaging and CarlaAir).

Two run modes
------------
1) metering mode (default): rays only in a small window around the target projection -- fast, so large
2) imaging mode (--tiles N): render the whole frame as RGB / depth / target mask and export PNG figures.

Usage
----
    python soft_render.py --scenes 8 --frames 8 --out rho_scan.json
    python soft_render.py --scenes 2 --frames 1 --tiles 6 --tile-dir tiles
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT44 = os.path.abspath(os.path.join(HERE, '..'))


# --------------------------------------------------------------------------- #
# risk_gate source of truth (same locations as s_device_feasible / feasibility_gate)
# --------------------------------------------------------------------------- #
def _load_rg():
    for c in (HERE, os.path.join(ROOT44, '05_风险闸门真相源'),
              os.path.join(HERE, '..', '..', '41_风险闸门')):
        p = os.path.join(c, 'risk_gate.py')
        if os.path.isfile(p):
            sys.path.insert(0, c)
            import risk_gate  # noqa: E402
            return risk_gate
    raise FileNotFoundError('cannot find risk_gate.py (expected beside this script or in ../05_risk_gate_source)')


rg = _load_rg()
DEFAULT_GEN = rg.DEFAULT_GEN
DEFAULT_OCC = rg.DEFAULT_OCC


def _load_gate():
    sys.path.insert(0, HERE)
    import feasibility_gate  # noqa: E402
    return feasibility_gate


# target bounding-sphere radius: same as the sampling radius of gd._visibility (one convention)
TGT_R = 0.28


# --------------------------------------------------------------------------- #
# ray primitives (pure numpy)
# --------------------------------------------------------------------------- #
def _cam_basis(cam):
    """Reuse gen_data._basis to obtain (right, up, fwd)."""
    import gen_data as gd  # noqa: E402
    return gd._basis(cam)


def pixel_rays(cam, px, py):
    """Pixel coordinates -> (origin, dir). dir is unnormalised but monotone in the true direction.

    Inverse of gd.project: d = z * (f + X*r + Y*u), X=(px-cx)/fx, Y=(py-cy)/fy.
    """
    r, u, f = _cam_basis(cam)
    X = (np.asarray(px, float) - cam['cx']) / cam['fx']
    Y = (np.asarray(py, float) - cam['cy']) / cam['fy']
    d = f[None, :] + X[:, None] * r[None, :] + Y[:, None] * u[None, :]
    n = np.linalg.norm(d, axis=1, keepdims=True)
    o = np.repeat(cam['pos'][None, :], d.shape[0], axis=0)
    return o, d / np.maximum(n, 1e-12)


def ray_box(o, d, bmin, bmax):
    """ray-AABB slab method, returns the nearest positive hit distance (no hit = inf)."""
    invd = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t1 = (bmin[None, :] - o) * invd
    t2 = (bmax[None, :] - o) * invd
    tn = np.minimum(t1, t2).max(axis=1)
    tf = np.maximum(t1, t2).min(axis=1)
    t = np.maximum(tn, 0.0)                       # 0 when the camera sits inside the box
    hit = (tf >= tn) & (tf >= 0.0)
    return np.where(hit, t, np.inf)


def ray_sphere(o, d, c, r):
    """ray-sphere, returns the nearest positive hit distance (no hit = inf)."""
    oc = o - c[None, :]
    b = (oc * d).sum(axis=1)
    cc = (oc * oc).sum(axis=1) - r * r
    disc = b * b - cc
    ok = disc >= 0.0
    sq = np.sqrt(np.maximum(disc, 0.0))
    t0 = -b - sq
    t1 = -b + sq
    t = np.where(t0 >= 0.0, t0, t1)
    return np.where(ok & (t >= 0.0), t, np.inf)


# --------------------------------------------------------------------------- #
# scene reproduction (equivalent to s_device_feasible._scene_regen, but keeps ugv / yaw)
# --------------------------------------------------------------------------- #
def build_scene(gd, seed, z_target, uav_h, p, ceiling):
    """Reproduce the scene with exactly the rng sequence of run_height_typology."""
    rng = np.random.default_rng(seed)
    occ_counts = gd._occ_counts_for(rng, p['occ_types'], p['density'], 18.0)
    bounds, boxes, _ = gd.gen_scene(rng, occ_counts)
    if ceiling and ceiling > 0:
        L = bounds[1] - bounds[0]
        Wd = bounds[3] - bounds[2]
        boxes.append({'center': [0.0, 0.0, float(ceiling)],
                      'size': [L + 4.0, Wd + 4.0, 0.5], 'kind': 'ceiling'})
    n_obj = int(rng.integers(1, p['max_objs'] + 1))
    pos, _ = gd.make_motion(rng, bounds, n_obj, p['frames'], p['dt'], p['motive'])
    zoff = rng.uniform(-p['jitter'], p['jitter'], size=n_obj)
    pos[..., 2] = float(z_target) + zoff[None, :]
    ugv, uav, ugv_yaw, uav_yaw = gd.make_robot_traj(
        rng, bounds, p['frames'], p['dt'], uav_h, pos,
        p['uav_pitch'], p['uav_side'], follow=True, lag=p['follow_lag'])
    return dict(bounds=bounds, boxes=boxes, pos=pos,
                ugv=ugv, uav=uav, ugv_yaw=ugv_yaw, uav_yaw=uav_yaw)


# --------------------------------------------------------------------------- #
# pixel-level visible fraction rho
# --------------------------------------------------------------------------- #
def target_rho(cam, target, boxes, win_cap=48, win_pad=2.6):
    """Visible pixel fraction of the target in the camera image, rho in [0,1].

    Method: locate the target projection, then cast one ray per pixel in a window around it;
          ref = pixels hitting the bounding sphere (how much target is visible with no occluder);
          vis = pixels hitting the sphere with no nearer occluder box in front;
          rho = vis / ref. ref=0 means the target is outside the frame or too small -> rho=0.
    """
    import gen_data as gd  # noqa: E402

    q, z = gd.project(cam, target)
    if q is None:
        return 0.0, 0
    px, py = float(q[0]), float(q[1])

    # screen radius (pinhole approximation of the sphere), window = win_pad times that
    r_scr = cam['fx'] * TGT_R / max(z, 1e-3)
    half = int(np.clip(math.ceil(r_scr * win_pad), 6, win_cap))

    xs = np.arange(int(px) - half, int(px) + half + 1)
    ys = np.arange(int(py) - half, int(py) + half + 1)
    gx, gy = np.meshgrid(xs, ys)
    gx = gx.ravel().astype(float)
    gy = gy.ravel().astype(float)
    # pixels outside the frame are dropped (mirrors the in_fov convention)
    inside = (gx >= 0) & (gx < cam['W']) & (gy >= 0) & (gy < cam['H'])
    if not inside.any():
        return 0.0, 0
    gx, gy = gx[inside], gy[inside]

    o, d = pixel_rays(cam, gx, gy)
    t_s = ray_sphere(o, d, np.asarray(target, float), TGT_R)
    mask_t = np.isfinite(t_s)
    if not mask_t.any():
        return 0.0, 0
    ref = int(mask_t.sum())

    t_box = np.full(gx.shape[0], np.inf)
    for bx in boxes:
        b = bx
        if isinstance(bx, dict):
            c = np.asarray(bx['center'], float)
            s = np.asarray(bx['size'], float)
        else:
            c = (np.asarray(bx.bmin, float) + np.asarray(bx.bmax, float)) / 2.0
            s = np.asarray(bx.bmax, float) - np.asarray(bx.bmin, float)
        t_box = np.minimum(t_box, ray_box(o, d, c - s / 2.0, c + s / 2.0))
    # an occluder counts only if it is in front of (nearer than) the target, with a 1 cm tolerance
    vis = mask_t & (t_box < (t_s - 1e-2))
    visible = int(mask_t.sum() - vis.sum())
    return float(np.clip(visible / max(1, ref), 0.0, 1.0)), ref


def frame_levels(gd, sc, k, boxes, p, W, H):
    """Pixel-level L0/L1/L2 for every target in one frame (aligned with risk_gate.run_height_typology)."""
    cam_f = gd.make_cam(sc['ugv'][k], sc['ugv_yaw'][k], 7.0, W, H)          # UGV looking level
    cam_d = gd.make_cam(sc['uav'][k], float(sc['uav_yaw'][k]),
                        p['uav_pitch'], W, H)                                # UAV looking down
    out = []
    for j in range(sc['pos'].shape[1]):
        tgt = sc['pos'][k][j]
        qf, _ = gd.project(cam_f, tgt)
        qd, _ = gd.project(cam_d, tgt)
        inf_f = (qf is not None) and (-8 <= qf[0] < cam_f['W'] + 8) and (-8 <= qf[1] < cam_f['H'] + 8)
        inf_d = (qd is not None) and (-8 <= qd[0] < cam_d['W'] + 8) and (-8 <= qd[1] < cam_d['H'] + 8)

        rho_f, _ = target_rho(cam_f, tgt, boxes)
        rho_d, _ = target_rho(cam_d, tgt, boxes)
        rf = rho_f >= gd.VIS_THR
        rd = rho_d >= gd.VIS_THR
        vf = 1 if (rf and inf_f) else 0
        vd = 1 if (rd and inf_d) else 0
        L = gd._occ_level(vd, vf)
        out.append(dict(L=int(L), vf=vf, vd=vd,
                        rho_f=round(float(rho_f), 4), rho_d=round(float(rho_d), 4),
                        in_fov_f=bool(inf_f), in_fov_d=bool(inf_d)))
    return out


# --------------------------------------------------------------------------- #
# full-frame imaging (paper figures / tiles)
# --------------------------------------------------------------------------- #
def render_full(cam, boxes, targets, W, H, reachable=None):
    """Full-frame render: RGB (semantic shading) + depth false colour + target mask. Pure numpy + PIL."""
    from PIL import Image

    KIND_RGB = {
        'wall': (140, 138, 132), 'trunk': (92, 72, 52), 'canopy': (66, 104, 62),
        'furniture': (110, 95, 75), 'person': (150, 70, 70), 'ceiling': (96, 96, 104),
    }
    ys, xs = np.mgrid[0:H, 0:W]
    gx = xs.ravel().astype(float) + 0.5
    gy = ys.ravel().astype(float) + 0.5
    o, d = pixel_rays(cam, gx, gy)

    t_box = np.full(gx.shape[0], np.inf)
    id_box = np.full(gx.shape[0], -1, dtype=np.int32)
    kind_of = []
    for bi, bx in enumerate(boxes):
        if isinstance(bx, dict):
            c = np.asarray(bx['center'], float)
            s = np.asarray(bx['size'], float)
            kind = bx.get('kind', 'obstacle')
        else:
            c = (np.asarray(bx.bmin, float) + np.asarray(bx.bmax, float)) / 2.0
            s = np.asarray(bx.bmax, float) - np.asarray(bx.bmin, float)
            kind = getattr(bx, 'kind', 'obstacle')
        kind_of.append(kind)
        t = ray_box(o, d, c - s / 2.0, c + s / 2.0)
        upd = t < t_box
        t_box = np.where(upd, t, t_box)
        id_box = np.where(upd, bi, id_box)

    # ground at z=0 (rays going down)
    with np.errstate(divide='ignore', invalid='ignore'):
        t_g = np.where(d[:, 2] < -1e-6, -cam['pos'][2] / d[:, 2], np.inf)
    t_s = np.full(gx.shape[0], np.inf)
    for ti, tg in enumerate(targets):
        t = ray_sphere(o, d, np.asarray(tg, float), TGT_R)
        if ti == 0:
            t_s = t
        else:
            t_s = np.minimum(t_s, t)

    # composite: target in front -> boxes -> ground -> sky
    rgb = np.zeros((gx.shape[0], 3), np.uint8)
    sky = np.array([176, 196, 222], np.uint8)
    ground = np.array([118, 116, 110], np.uint8)
    rgb[:] = sky
    m_g = np.isfinite(t_g) & (t_g < 1e6)
    rgb[m_g] = ground
    m_b = np.isfinite(t_box) & (t_box < t_g) & (t_box < 1e6)
    for bi, kind in enumerate(kind_of):
        sel = m_b & (id_box == bi)
        if sel.any():
            rgb[sel] = np.array(KIND_RGB.get(kind, (120, 120, 120)), np.uint8)
    reach = np.ones(gx.shape[0], bool) if reachable is None else reachable
    m_t = np.isfinite(t_s) & (t_s < t_box) & (t_s < 1e6)
    rgb[m_t & reach] = np.array([225, 60, 60], np.uint8)      # visible target: red
    rgb[m_t & (~(m_t & reach) if False else ~reach)] = np.array([90, 30, 30], np.uint8)

    depth = np.where(np.isfinite(np.minimum(np.minimum(t_box, t_g), t_s)),
                     np.minimum(np.minimum(t_box, t_g), t_s), 0.0)
    dmax = float(np.nanmax(depth)) if depth.size else 1.0
    dv = np.clip(depth / max(dmax, 1e-3), 0, 1)
    dep = (255 * (1.0 - dv)).astype(np.uint8)

    return (Image.fromarray(rgb.reshape(H, W, 3)),
            Image.fromarray(dep.reshape(H, W)),
            m_t.reshape(H, W))


# --------------------------------------------------------------------------- #
# sweep
# --------------------------------------------------------------------------- #
def scan(occ, gd, p, gate, progress=True):
    """Two-route sweep over (target height x UAV station height), returning structured results."""
    tHeights = p['heights']
    uav_hs = p['uav_hs']
    res = {}
    for zt in tHeights:
        rows = []
        for uh in uav_hs:
            cnt = {0: 0, 1: 0, 2: 0}
            rhos_u, rhos_g = [], []
            for s in range(p['scenes']):
                seed = p['base_seed'] + s * 101 + int(zt * 7)
                sc = build_scene(gd, seed, zt, uh, p, p['ceiling'])
                boxes_without_ceiling = [b for b in sc['boxes']
                                         if not (isinstance(b, dict) and b.get('kind') == 'ceiling')]
                gj = gate.judge(uh, sc['uav'], sc['boxes'], p['gp'])
                for k in range(min(p['frames'], sc['pos'].shape[0])):
                    levels = frame_levels(gd, sc, k, boxes_without_ceiling, p, p['W'], p['H'])
                    for lv in levels:
                        cnt[lv['L']] += 1
                        rhos_u.append(lv['rho_d'])
                        rhos_g.append(lv['rho_f'])
            n = max(1, sum(cnt.values()))
            rows.append(dict(uav_h=float(uh), L2=round(cnt[2] / n, 4),
                             L1=round(cnt[1] / n, 4), L0=round(cnt[0] / n, 4),
                             n=int(n), rho_uav=round(float(np.mean(rhos_u)), 4),
                             rho_ugv=round(float(np.mean(rhos_g)), 4)))
            if progress:
                print('    z=%.1f h_u=%5.1f  L2=%.3f  rho_uav=%.3f rho_ugv=%.3f'
                      % (zt, uh, cnt[2] / n, np.mean(rhos_u), np.mean(rhos_g)))

        gjson = []
        info = {}
        for row, uh in zip(rows, uav_hs):
            seed0 = p['base_seed'] + int(zt * 7)
            sc0 = build_scene(gd, seed0, zt, uh, p, p['ceiling'])
            gj = gate.judge(uh, sc0['uav'], sc0['boxes'], p['gp'])
            row['feasible'] = bool(gj['feasible'])
            row['reason'] = gj['reason']
            row['min_dist'] = (None if gj['min_dist'] is None
                               else round(float(gj['min_dist']), 3))
            gjson.append(row)
        CA = [1.0 - r['L2'] for r in gjson]
        CB = [1.0 - r['L2'] for r in gjson if r['feasible']]
        cA = max(CA) if CA else None
        cB = max(CB) if CB else None
        res[str(zt)] = dict(
            per_uav_h=gjson,
            C_A_best=round(cA, 4) if cA is not None else None,
            C_B_best=round(cB, 4) if cB is not None else None,
            delta_best=(round(cA - cB, 4) if (cA is not None and cB is not None)
                        else (round(cA, 4) if cA is not None else None)),
            n_feasible=sum(1 for r in gjson if r['feasible']),
            n_total=len(gjson))
        info = res[str(zt)]
        if progress:
            print('    -> C_A_best=%s C_B_best=%s  delta_best=%s  (feasible %d/%d)'
                  % (info['C_A_best'], info['C_B_best'], info['delta_best'],
                     info['n_feasible'], info['n_total']))
    return res


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description='Local software raster render layer (L2.5, image-proxy level)')
    ap.add_argument('--gen-data-dir', default=DEFAULT_GEN)
    ap.add_argument('--occ-dir', default=DEFAULT_OCC)
    ap.add_argument('--scenes', type=int, default=8)
    ap.add_argument('--frames', type=int, default=8)
    ap.add_argument('--heights', type=float, nargs='+', default=[0.3, 2.0, 5.0, 10.0])
    ap.add_argument('--uav-hs', type=float, nargs='+',
                    default=[3.0, 4.5, 6.0, 7.5, 9.0, 12.0])
    ap.add_argument('--ceiling', type=float, default=8.0)
    ap.add_argument('--clearance', type=float, default=0.6)
    ap.add_argument('--density', default='medium', choices=['sparse', 'medium', 'dense'])
    ap.add_argument('--occ-types', default='wall,trunk,canopy',
                    help='occluder types (same convention as risk_gate by default: wall,trunk,canopy)')
    ap.add_argument('--no-feasibility', action='store_true', help='disable the feasibility gate (sanity)')
    ap.add_argument('--W', type=int, default=320)
    ap.add_argument('--H', type=int, default=200)
    ap.add_argument('--seed', type=int, default=20260918)
    ap.add_argument('--tiles', type=int, default=0, help='export N full-frame PNG renders')
    ap.add_argument('--tile-dir', default=None)
    ap.add_argument('--out', default=None)
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()

    if not os.path.isdir(a.gen_data_dir):
        raise SystemExit('gen_data directory does not exist: %s (use --gen-data-dir)' % a.gen_data_dir)
    if not os.path.isdir(a.occ_dir):
        raise SystemExit('occlusion directory does not exist: %s (use --occ-dir)' % a.occ_dir)
    occ, gd = rg._load_modules(a.gen_data_dir, a.occ_dir)

    gate = _load_gate()
    gp = gate.GateParams(ceiling=a.ceiling, clearance=a.clearance,
                         apply=not a.no_feasibility)

    occ_types = [t.strip() for t in a.occ_types.split(',') if t.strip()]
    occ_types = [t for t in occ_types if t in gd.OCC_TYPES]
    if not occ_types:
        occ_types = ['wall', 'trunk', 'canopy']        # same default as risk_gate

    p = dict(scenes=a.scenes, frames=a.frames, dt=0.5, max_objs=3, motive='mix',
             jitter=0.05, occ_types=occ_types, density=a.density,
             uav_pitch=55.0, uav_side=60.0, follow_lag=0.35,
             heights=a.heights, uav_hs=a.uav_hs, ceiling=a.ceiling,
             W=a.W, H=a.H, base_seed=a.seed, gp=gp)

    t0 = time.time()
    print('=== local software raster render layer (L2.5, image-proxy level) ===')
    print('gate params: %s | target heights=%s | stations=%s | scenes=%d frames=%d | %dx%d'
          % (gp, a.heights, a.uav_hs, a.scenes, a.frames, a.W, a.H))
    res = scan(occ, gd, p, gate, progress=not a.quiet)

    if a.tiles > 0:
        tdir = a.tile_dir or os.path.join(HERE, 'tiles')
        os.makedirs(tdir, exist_ok=True)
        # tile picks the target height that "explains the most" under constrained airspace (5 m by default:
        # a low target has no blind band and a very high one defeats both aircraft), not merely the last one
        zt = a.heights[min(2, len(a.heights) - 1)]
        n = 0
        for uh in a.uav_hs:
            if n >= a.tiles:
                break
            sc = build_scene(gd, p['base_seed'] + int(zt * 7), zt, uh, p, p['ceiling'])
            boxes_no_ceil = [b for b in sc['boxes']
                             if not (isinstance(b, dict) and b.get('kind') == 'ceiling')]
            k = 0
            cam_d = gd.make_cam(sc['uav'][k], float(sc['uav_yaw'][k]), p['uav_pitch'], a.W, a.H)
            cam_f = gd.make_cam(sc['ugv'][k], sc['ugv_yaw'][k], 7.0, a.W, a.H)
            tgts = [sc['pos'][k][j] for j in range(sc['pos'].shape[1])]
            for tag, cam in (('uav', cam_d), ('ugv', cam_f)):
                im_rgb, im_dep, _ = render_full(cam, boxes_no_ceil, tgts, a.W, a.H)
                im_rgb.save(os.path.join(tdir, 'tile_z%s_h%s_%s_rgb.png'
                                         % (str(zt).replace('.', 'p'), str(uh).replace('.', 'p'), tag)))
                im_dep.save(os.path.join(tdir, 'tile_z%s_h%s_%s_depth.png'
                                         % (str(zt).replace('.', 'p'), str(uh).replace('.', 'p'), tag)))
            n += 1
        print('exported %d tile groups -> %s' % (n, tdir))

    payload = dict(
        meta=dict(level='L2.5-soft-raster', generated=time.strftime('%Y-%m-%d %H:%M:%S'),
                  params=dict(scenes=a.scenes, frames=a.frames, heights=a.heights,
                              uav_hs=a.uav_hs, ceiling=a.ceiling, clearance=a.clearance,
                              density=a.density, W=a.W, H=a.H, seed=a.seed,
                              apply_feasibility=not a.no_feasibility),
                  gate=gp.to_dict(),
                  alignment=dict(vis_thr=float(gd.VIS_THR),
                                 target_radius=TGT_R,
                                 level_fn='gd._occ_level(vd, vf)',
                                 fov_bounds='(-8 .. W+8) same as risk_gate')),
        results=res)

    out = a.out or os.path.join(HERE, 'rho_scan.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print('\nwrote %s (%.1f s)' % (out, time.time() - t0))

    print('\n%-8s %10s %10s %10s %8s' % ('target h', 'C_A_best', 'C_B_best', 'delta_best', 'feasible'))
    for zt in a.heights:
        r = res[str(zt)]
        print('%-8.1f %10s %10s %10s %5d/%d'
              % (zt, r['C_A_best'], r['C_B_best'], r['delta_best'],
                 r['n_feasible'], r['n_total']))


if __name__ == '__main__':
    main()
