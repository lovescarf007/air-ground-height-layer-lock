#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""本机软件光栅渲染层（L2.5 图像代理级）—— 不用 UE / CarlaAir 也能出像素级证据。

为什么需要这一层
----------------
原三层结构是：L1 几何级（risk_gate，目标包围球上 5 点采样射线）→ L2 动态级（Gazebo）
→ L3 图像级（CarlaAir，需 4090）。本机既跑不了 Gazebo（wsl.exe 被封禁）也跑不了 CarlaAir。

但真正的"图像级"本质不是"用 UE 画得好看"，而是：**用像素级可见占比 ρ 替代单点可见性
来度量遮挡**。这一层可以在本机用纯 numpy 做出来 —— 对 UAV / UGV 两台相机发像素射线，
与遮挡体 AABB 做 ray-box 求交、与目标包围球做 ray-sphere 求交，得到
    ρ = 目标可见像素数 / 目标在无遮挡时的投影像素数
这就是 CarlaAir 里语义分割图上算出来的那个量的几何等价物（渲染督察：注释/'explain' 层）。

为了保证跨层可比，本模块**不发明任何新口径**：
  * 场景/运动/相机一律复用 risk_gate 用的 gd.* 原语（同一 rng 序列）；
  * 可见性阈值一律用 gd.VIS_THR；
  * 等级判定一律用 gd._occ_level(vd, vf)，参数顺序与 risk_gate 逐行对齐；
  * 出锥判定一律用 risk_gate 的 (-8 .. W+8) 宽松边界；
  * 可行性门一律用 feasibility_gate.judge（与几何级、与未来 CarlaAir 级同一份代码）。

两种运行模式
------------
1) 计量模式（默认）：只对目标投影周围的小窗口发射线，快，可做大规模 (z_t × h_u) 扫描。
2) 成图模式（--tiles N）：整幅渲染 RGB / 深度 / 目标掩膜，导出 PNG 作论文示意图。

用法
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
# risk_gate 真相源（与 s_device_feasible / feasibility_gate 同 pots）
# --------------------------------------------------------------------------- #
def _load_rg():
    for c in (HERE, os.path.join(ROOT44, '05_风险闸门真相源'),
              os.path.join(HERE, '..', '..', '41_风险闸门')):
        p = os.path.join(c, 'risk_gate.py')
        if os.path.isfile(p):
            sys.path.insert(0, c)
            import risk_gate  # noqa: E402
            return risk_gate
    raise FileNotFoundError('找不到 risk_gate.py（应与本脚本同目录或位于 ../05_风险闸门真相源）')


rg = _load_rg()
DEFAULT_GEN = rg.DEFAULT_GEN
DEFAULT_OCC = rg.DEFAULT_OCC


def _load_gate():
    sys.path.insert(0, HERE)
    import feasibility_gate  # noqa: E402
    return feasibility_gate


# 目标包围球半径：与 gd._visibility 的采样半径一致（口径同源）
TGT_R = 0.28


# --------------------------------------------------------------------------- #
# 射线原语（纯 numpy）
# --------------------------------------------------------------------------- #
def _cam_basis(cam):
    """复用 gen_data._basis，得到 (right, up, fwd)。"""
    import gen_data as gd  # noqa: E402
    return gd._basis(cam)


def pixel_rays(cam, px, py):
    """像素坐标 -> (origin, dir)。dir 未归一化但单调等价于真实方向。

    反解 gd.project：d = z * (f + X*r + Y*u)，X=(px-cx)/fx，Y=(py-cy)/fy。
    """
    r, u, f = _cam_basis(cam)
    X = (np.asarray(px, float) - cam['cx']) / cam['fx']
    Y = (np.asarray(py, float) - cam['cy']) / cam['fy']
    d = f[None, :] + X[:, None] * r[None, :] + Y[:, None] * u[None, :]
    n = np.linalg.norm(d, axis=1, keepdims=True)
    o = np.repeat(cam['pos'][None, :], d.shape[0], axis=0)
    return o, d / np.maximum(n, 1e-12)


def ray_box(o, d, bmin, bmax):
    """ray-AABB slab 法，返回最近正命中距离（未命中 = inf）。"""
    invd = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
    t1 = (bmin[None, :] - o) * invd
    t2 = (bmax[None, :] - o) * invd
    tn = np.minimum(t1, t2).max(axis=1)
    tf = np.maximum(t1, t2).min(axis=1)
    t = np.maximum(tn, 0.0)                       # 相机在盒内时取 0
    hit = (tf >= tn) & (tf >= 0.0)
    return np.where(hit, t, np.inf)


def ray_sphere(o, d, c, r):
    """ray-sphere，返回最近正命中距离（未命中 = inf）。"""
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
# 场景复现（与 s_device_feasible._scene_regen 逐等价，但保留 ugv / yaw）
# --------------------------------------------------------------------------- #
def build_scene(gd, seed, z_target, uav_h, p, ceiling):
    """用与 run_height_typology 完全相同的 rng 序列复现场景。"""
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
# 像素级可见占比 ρ
# --------------------------------------------------------------------------- #
def target_rho(cam, target, boxes, win_cap=48, win_pad=2.6):
    """目标在相机图像中的可见像素占比 ρ ∈ [0,1]。

    做法：先在图像上定位目标的投影，取其周围窗口逐像素发射线；
          ref = 命中包围球的像素数（等价于"无遮挡时能看到多少目标"）；
          vis = 命中球、且近侧无更近遮挡盒的像素数。
          ρ   = vis / ref。ref=0 表示目标不在画幅内/太小 → ρ=0。
    """
    import gen_data as gd  # noqa: E402

    q, z = gd.project(cam, target)
    if q is None:
        return 0.0, 0
    px, py = float(q[0]), float(q[1])

    # 屏幕半径（针孔下球的近似投影半径），窗口取它的 win_pad 倍
    r_scr = cam['fx'] * TGT_R / max(z, 1e-3)
    half = int(np.clip(math.ceil(r_scr * win_pad), 6, win_cap))

    xs = np.arange(int(px) - half, int(px) + half + 1)
    ys = np.arange(int(py) - half, int(py) + half + 1)
    gx, gy = np.meshgrid(xs, ys)
    gx = gx.ravel().astype(float)
    gy = gy.ravel().astype(float)
    # 画幅外像素直接丢弃（与 in_fov 口径呼应）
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
    # 遮挡物必须在目标之前（更近）才算挡住，留 1cm 数值容差
    vis = mask_t & (t_box < (t_s - 1e-2))
    visible = int(mask_t.sum() - vis.sum())
    return float(np.clip(visible / max(1, ref), 0.0, 1.0)), ref


def frame_levels(gd, sc, k, boxes, p, W, H):
    """一帧内所有目标的像素级 L0/L1/L2（与 risk_gate.run_height_typology 逐行对齐）。"""
    cam_f = gd.make_cam(sc['ugv'][k], sc['ugv_yaw'][k], 7.0, W, H)          # UGV 平视
    cam_d = gd.make_cam(sc['uav'][k], float(sc['uav_yaw'][k]),
                        p['uav_pitch'], W, H)                                # UAV 俯视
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
# 整幅成图（论文示意图 / tile）
# --------------------------------------------------------------------------- #
def render_full(cam, boxes, targets, W, H, reachable=None):
    """整幅渲染：RGB(语义着色) + 深度伪彩 + 目标掩膜。纯 numpy + PIL。"""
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

    # 地面 z=0（射线向下）
    with np.errstate(divide='ignore', invalid='ignore'):
        t_g = np.where(d[:, 2] < -1e-6, -cam['pos'][2] / d[:, 2], np.inf)
    t_s = np.full(gx.shape[0], np.inf)
    for ti, tg in enumerate(targets):
        t = ray_sphere(o, d, np.asarray(tg, float), TGT_R)
        if ti == 0:
            t_s = t
        else:
            t_s = np.minimum(t_s, t)

    # 合成：目标最前 → 盒体 → 地面 → 天空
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
    rgb[m_t & reach] = np.array([225, 60, 60], np.uint8)      # 可见目标：红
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
# 扫描
# --------------------------------------------------------------------------- #
def scan(occ, gd, p, gate, progress=True):
    """(目标高度 × UAV 站位高度) 双路线扫描，返回结构化结果。"""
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
            print('    -> C_A_best=%s C_B_best=%s  Δ_best=%s  (可行 %d/%d)'
                  % (info['C_A_best'], info['C_B_best'], info['delta_best'],
                     info['n_feasible'], info['n_total']))
    return res


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description='本机软件光栅渲染层（L2.5 图像代理级）')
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
                    help='遮挡体类型（默认与 risk_gate 口径一致：wall,trunk,canopy）')
    ap.add_argument('--no-feasibility', action='store_true', help='关闭可行性门（sanity）')
    ap.add_argument('--W', type=int, default=320)
    ap.add_argument('--H', type=int, default=200)
    ap.add_argument('--seed', type=int, default=20260918)
    ap.add_argument('--tiles', type=int, default=0, help='导出 N 张整幅渲染 PNG')
    ap.add_argument('--tile-dir', default=None)
    ap.add_argument('--out', default=None)
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()

    if not os.path.isdir(a.gen_data_dir):
        raise SystemExit('gen_data 目录不存在：%s（用 --gen-data-dir 指定）' % a.gen_data_dir)
    if not os.path.isdir(a.occ_dir):
        raise SystemExit('occlusion 目录不存在：%s（用 --occ-dir 指定）' % a.occ_dir)
    occ, gd = rg._load_modules(a.gen_data_dir, a.occ_dir)

    gate = _load_gate()
    gp = gate.GateParams(ceiling=a.ceiling, clearance=a.clearance,
                         apply=not a.no_feasibility)

    occ_types = [t.strip() for t in a.occ_types.split(',') if t.strip()]
    occ_types = [t for t in occ_types if t in gd.OCC_TYPES]
    if not occ_types:
        occ_types = ['wall', 'trunk', 'canopy']        # 与 risk_gate 默认一致

    p = dict(scenes=a.scenes, frames=a.frames, dt=0.5, max_objs=3, motive='mix',
             jitter=0.05, occ_types=occ_types, density=a.density,
             uav_pitch=55.0, uav_side=60.0, follow_lag=0.35,
             heights=a.heights, uav_hs=a.uav_hs, ceiling=a.ceiling,
             W=a.W, H=a.H, base_seed=a.seed, gp=gp)

    t0 = time.time()
    print('=== 本机软件光栅渲染层（L2.5 图像代理级） ===')
    print('门参数：%s | 目标高度=%s | 站位=%s | scenes=%d frames=%d | %dx%d'
          % (gp, a.heights, a.uav_hs, a.scenes, a.frames, a.W, a.H))
    res = scan(occ, gd, p, gate, progress=not a.quiet)

    if a.tiles > 0:
        tdir = a.tile_dir or os.path.join(HERE, 'tiles')
        os.makedirs(tdir, exist_ok=True)
        # tile 取"受限空域下最能说明问题"的目标高度（默认 5m：低目标无盲带、
        # 过高目标双机皆失效），而不是最后一个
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
        print('导出 %d 组 tile -> %s' % (n, tdir))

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
                                 fov_bounds='(-8 .. W+8) 同 risk_gate')),
        results=res)

    out = a.out or os.path.join(HERE, 'rho_scan.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print('\n写出 %s（%.1f s）' % (out, time.time() - t0))

    print('\n%-8s %10s %10s %10s %8s' % ('目标高', 'C_A_best', 'C_B_best', 'Δ_best', '可行'))
    for zt in a.heights:
        r = res[str(zt)]
        print('%-8.1f %10s %10s %10s %5d/%d'
              % (zt, r['C_A_best'], r['C_B_best'], r['delta_best'],
                 r['n_feasible'], r['n_total']))


if __name__ == '__main__':
    main()
