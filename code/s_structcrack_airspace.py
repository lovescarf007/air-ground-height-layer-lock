#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R3+R10 稿①「结构裂缝」· 空域需求曲线 + 传感器受控消融。

## 两个本机可做的补充仿真（envelope 网格太粗，答不了这两个问题）

### (A) 空域需求 h*(z_t)
envelope 的限高档位只有 {0,4,6,8,12,20}，只能看出"越限越盲"，答不出
**"要多高空域才能把盲带压下去"**。本脚本用细网格
ceilings = 8..40，对每个 z_t 找

        h*(z_t) = min{ C : L2@bestFeasible(C, z_t) ≤ τ }      (默认 τ=0.05)

即"使双盲基本消失所需的空域下限"。预期随 z_t 单调上升 → 量化
「使 Δ 消失所需空域随 z_t 增长」。

### (B) 传感器受控消融
在**固定** ceiling=8（本机限高）、z_t∈{10,15} 下，只改一个变量：
  * uav_pitch ∈ {35,45,55,65,75}（UAV 下视俯角）
  * uav_fov  / ugv_fov ∈ {45,60,90,120}（FOV）
其余（场景 seed、运动、遮挡、UGV pitch=7°、分辨率）**逐字节不变**。
目的：判定盲带是"几何/高度层"问题还是"传感器参数"问题。
FOV 在 run_height_typology 里是硬编码 60°，这里用**包装 gd.make_cam** 的方式
按 pitch 区分 UAV/UGV 注入，绝不改 risk_gate 源码。

## 口径
L2(双盲) = 1 − U(并集覆盖)，精确恒等式；主指标 L2@bestFeasible
= 在**限高门后最优可行站位**上的残余双盲（规划器已尽力，仍是这个数）。
"""
from __future__ import annotations
import argparse, csv, json, os, sys, time
import numpy as np

def _D(*parts):
    """Release-tree data root (the development tree uses a different folder name)."""
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _c in (os.path.join(_root, "results", *parts),
               os.path.join(_root, "results", "provenance", *parts),
               os.path.join(_root, *parts)):
        if os.path.exists(_c):
            return _c
    return os.path.join(_root, "results", *parts)


HERE = os.path.dirname(os.path.abspath(__file__))
# risk_gate / soft_render / feasibility_gate 与本脚本同目录（发布包里一起走）。
# 开发机上若要用外部副本，设 ROUND4_PROTO 指向那个目录即可。
R4 = os.environ.get("ROUND4_PROTO", HERE)
if R4 not in sys.path:
    sys.path.insert(0, R4)
import risk_gate as rg            # noqa: E402
import soft_render as SR          # noqa: E402
import feasibility_gate as FG     # noqa: E402

OUT = _D("airspace")

UNIFIED = dict(frames=12, dt=0.25, max_objs=3, motive='mix', jitter=0.30,
               uav_pitch=55.0, uav_side=60.0, follow_lag=0.35, W=320, H=200,
               occ_types=['wall', 'trunk', 'canopy'])
UGV_PITCH = 7.0


def scene_seed(base, ci, zi, si):
    return int(base) + si * 7919 + ci * 1009 + zi * 101


def _fmt(v):
    """0.0 与 None 都要能显示（不能用 `v or nan`，0.0 会被吞掉）。"""
    return float('nan') if v is None else float(v)


def mean_ci(x, boot=4000, seed=12345):
    a = np.asarray(list(x), float)
    a = a[np.isfinite(a)]
    if a.size == 0:
        return dict(mean=None, std=None, ci_lo=None, ci_hi=None, n=0)
    r = np.random.default_rng(seed)
    bs = a[r.integers(0, a.size, size=(boot, a.size))].mean(axis=1)
    return dict(mean=round(float(a.mean()), 6), std=round(float(a.std(ddof=1)), 6),
                ci_lo=round(float(np.percentile(bs, 2.5)), 6),
                ci_hi=round(float(np.percentile(bs, 97.5)), 6), n=int(a.size))


class FovPatch(object):
    """按 pitch 区分 UAV/UGV，注入 FOV（不改 risk_gate 源码）。"""

    def __init__(self, gd, uav_fov=None, ugv_fov=None):
        self.gd, self.uav_fov, self.ugv_fov = gd, uav_fov, ugv_fov
        self.orig = gd.make_cam

    def __enter__(self):
        gd, uf, gf, orig = self.gd, self.uav_fov, self.ugv_fov, self.orig

        def make_cam(pos, yaw, pitch_deg, W, H, fov_deg=60.0):
            if uf is not None and abs(pitch_deg - UGV_PITCH) > 1e-6:
                fov_deg = uf
            elif gf is not None and abs(pitch_deg - UGV_PITCH) <= 1e-6:
                fov_deg = gf
            return orig(pos, yaw, pitch_deg, W, H, fov_deg)
        gd.make_cam = make_cam
        return self

    def __exit__(self, *exc):
        self.gd.make_cam = self.orig
        return False


def scan_cell(occ, gd, base_seed, ci, z_list, scenes, uhs, ceiling, density,
              P, gp, uav_pitch=None):
    """返回 {z: dict(L2@bestFeasible, L2@bestOpen, chosen_hu, feas_frac, ...)}。"""
    pitch = UNIFIED['uav_pitch'] if uav_pitch is None else uav_pitch
    res = {}
    for zi, zt in enumerate(z_list):
        S, U = scenes, len(uhs)
        union = np.zeros((S, U))
        F = np.zeros((S, U), bool)
        for si in range(S):
            seed = scene_seed(base_seed, ci, zi, si)
            for ui, uh in enumerate(uhs):
                rng = np.random.default_rng(seed)
                counts, _do, _uo, _typ, _fail, n_tgt = rg.run_height_typology(
                    occ, gd, zt, rng, 1, P['frames'], P['dt'], P['max_objs'],
                    P['motive'], uh, pitch, P['uav_side'], P['follow_lag'],
                    P['occ_types'], density, P['W'], P['H'], P['jitter'])
                union[si, ui] = (counts[0] + counts[1]) / max(1, n_tgt)
                sc = SR.build_scene(gd, seed, zt, uh, P, ceiling)
                boxes = [b for b in sc['boxes']
                         if not (isinstance(b, dict) and b.get('kind') == 'ceiling')]
                F[si, ui] = bool(FG.judge(uh, sc['uav'], boxes, gp)['feasible'])
        has_f = F.any(axis=1)
        masked = np.where(F, union, -np.inf)
        ui_best = np.argmax(masked, axis=1)
        l2_feas = np.where(has_f, 1.0 - union[np.arange(S), np.clip(ui_best, 0, U - 1)], np.nan)
        l2_open = 1.0 - union.max(axis=1)
        hu_chosen = np.where(has_f, np.asarray(uhs)[np.clip(ui_best, 0, U - 1)], np.nan)
        res[zt] = dict(
            L2_bestFeasible=mean_ci(l2_feas[has_f]),
            L2_bestOpen=mean_ci(l2_open),
            chosen_hu_mean=round(float(np.nanmean(hu_chosen)), 3) if has_f.any() else None,
            chosen_hu_std=round(float(np.nanstd(hu_chosen)), 3) if has_f.any() else None,
            feasible_hu_frac=round(float(F.mean()), 4),
            frac_empty_feasible=round(float(1.0 - has_f.mean()), 4))
    return res


def base_P(density, ceiling):
    return dict(frames=UNIFIED['frames'], dt=UNIFIED['dt'], max_objs=UNIFIED['max_objs'],
                motive=UNIFIED['motive'], jitter=UNIFIED['jitter'],
                uav_pitch=UNIFIED['uav_pitch'], uav_side=UNIFIED['uav_side'],
                follow_lag=UNIFIED['follow_lag'], W=UNIFIED['W'], H=UNIFIED['H'],
                occ_types=list(UNIFIED['occ_types']), density=density,
                ceiling=ceiling, clearance=0.6, uav_h_min=1.0, uav_h_max=40.0,
                ceiling_in_clearance=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', default='airspace', choices=['airspace', 'sensor'])
    ap.add_argument('--gen-dir', default=rg.DEFAULT_GEN)
    ap.add_argument('--occ-dir', default=rg.DEFAULT_OCC)
    ap.add_argument('--scenes', type=int, default=40)
    ap.add_argument('--seed', type=int, default=20260919)
    ap.add_argument('--density', default='medium')
    ap.add_argument('--tau', type=float, default=0.05, help='判定"盲带基本消失"的阈值')
    ap.add_argument('--ceilings', type=float, nargs='+',
                    default=[8, 10, 12, 14, 16, 18, 20, 24, 28, 32, 40])
    ap.add_argument('--heights', type=float, nargs='+', default=[2.0, 5.0, 10.0, 15.0])
    ap.add_argument('--uav-hs', type=float, nargs='+',
                    default=[3.0, 4.5, 6.0, 7.5, 9.0, 12.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0])
    ap.add_argument('--out', default=OUT)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    try:
        occ, gd = rg._load_modules(a.gen_dir, a.occ_dir)
    except ImportError as e:
        sys.exit('Cannot import the scene engine: %s\n'
                 'occlusion.py and gen_data.py are not redistributed with this '
                 'package (see README section 2). Point --gen-dir / --occ-dir at a '
                 'directory that contains them, or set ROUND3_GEN_DIR and '
                 'ROUND3_OCC_DIR.' % e)
    uhs = sorted(set(a.uav_hs))
    t0 = time.time()

    if a.mode == 'airspace':
        rows, curve = [], {}
        for ci, ceiling in enumerate(a.ceilings):
            P = base_P(a.density, ceiling)
            gp = FG.GateParams(ceiling=float(ceiling), clearance=0.6,
                               uav_h_min=1.0, uav_h_max=40.0, apply=True)
            r = scan_cell(occ, gd, a.seed, ci, a.heights, a.scenes, uhs,
                          ceiling, a.density, P, gp)
            for z, v in r.items():
                rows.append(dict(mode='airspace', ceiling=ceiling, z_t=z, **v))
                print('  ceiling=%-5g z=%-5.1f L2@bestFeas=%.4f (CI %.4f~%.4f) '
                      'L2@open=%.4f  h_u*=%.1f  feas=%.3f'
                      % (ceiling, z, _fmt(v['L2_bestFeasible']['mean']),
                         _fmt(v['L2_bestFeasible']['ci_lo']),
                         _fmt(v['L2_bestFeasible']['ci_hi']),
                         _fmt(v['L2_bestOpen']['mean']), _fmt(v['chosen_hu_mean']),
                         v['feasible_hu_frac']))
        # ---- h*(z_t) ----
        for z in a.heights:
            sub = sorted([r for r in rows if r['z_t'] == z], key=lambda r: r['ceiling'])
            hit = [r for r in sub if r['L2_bestFeasible']['mean'] is not None
                   and r['L2_bestFeasible']['mean'] <= a.tau]
            miss_ = [r for r in sub if r['L2_bestFeasible']['mean'] is not None
                     and r['L2_bestFeasible']['mean'] > a.tau]
            curve[z] = dict(h_star=hit[0]['ceiling'] if hit else None,
                            h_star_L2=hit[0]['L2_bestFeasible']['mean'] if hit else None,
                            # h* 的真实落点区间：最后一个失败的限高档 ~ 第一个闭合的限高档
                            h_star_lo=max((r['ceiling'] for r in miss_), default=None),
                            h_star_lo_L2=max(((r['ceiling'], r['L2_bestFeasible']['mean'])
                                              for r in miss_), default=(None, None))[1],
                            closed=bool(hit),
                            min_L2_over_grid=min((r['L2_bestFeasible']['mean'] for r in sub
                                                  if r['L2_bestFeasible']['mean'] is not None),
                                                 default=None),
                            max_ceiling_tested=max(a.ceilings))
        print('\n[空域需求 h*(z_t)]  τ=%.3f' % a.tau)
        for z in a.heights:
            c = curve[z]
            print('  z_t=%-5.1f  h*=%s   区间=(%s, %s]  网格内最小 L2=%.4f  测试到 %gm'
                  % (z, ('%gm' % c['h_star']) if c['h_star'] is not None
                     else '>%g(未闭合)' % c['max_ceiling_tested'],
                     ('%g' % c['h_star_lo']) if c['h_star_lo'] is not None else '-',
                     ('%g' % c['h_star']) if c['h_star'] is not None else '-',
                     _fmt(c['min_L2_over_grid']), c['max_ceiling_tested']))

    else:  # sensor
        ceiling, heights = 8.0, [10.0, 15.0]
        rows = []
        abls = [('uav_pitch', p, None, None) for p in (35.0, 45.0, 55.0, 65.0, 75.0)]
        abls += [('uav_fov', None, f, None) for f in (45.0, 60.0, 90.0, 120.0)]
        abls += [('ugv_fov', None, None, f) for f in (45.0, 60.0, 90.0, 120.0)]
        for ci, (name, pitch, uf, gf) in enumerate(abls):
            P = base_P(a.density, ceiling)
            gp = FG.GateParams(ceiling=ceiling, clearance=0.6,
                               uav_h_min=1.0, uav_h_max=40.0, apply=True)
            with FovPatch(gd, uav_fov=uf, ugv_fov=gf):
                r = scan_cell(occ, gd, a.seed, ci, heights, a.scenes, uhs,
                              ceiling, a.density, P, gp, uav_pitch=pitch)
            for z, v in r.items():
                rows.append(dict(abl=name, value=pitch if pitch is not None else (uf or gf),
                                 z_t=z, **v))
                print('  %-10s=%-6g z=%-5.1f L2@bestFeas=%.4f (CI %.4f~%.4f)  L2@open=%.4f'
                      % (name, pitch if pitch is not None else (uf or gf), z,
                         _fmt(v['L2_bestFeasible']['mean']),
                         _fmt(v['L2_bestFeasible']['ci_lo']),
                         _fmt(v['L2_bestFeasible']['ci_hi']),
                         _fmt(v['L2_bestOpen']['mean'])))
        curve = {}

    meta = dict(kind='structcrack_airspace', mode=a.mode, tau=a.tau,
                scenes=a.scenes, seed_base=a.seed, density=a.density,
                ceilings=a.ceilings if a.mode == 'airspace' else [8.0],
                heights=a.heights if a.mode == 'airspace' else [10.0, 15.0],
                uav_hs=uhs,
                note='L2=1-U 精确恒等式；L2@bestFeasible = 限高门后最优可行站位上的残余双盲',
                elapsed_s=round(time.time() - t0, 1))
    payload = dict(meta=meta, rows=rows, h_star=curve)
    tag = 'airspace' if a.mode == 'airspace' else 'sensor'
    pj = os.path.join(a.out, '%s_evidence.json' % tag)
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
    with open(os.path.join(a.out, '%s_rows.csv' % tag), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        keys = ['ceiling', 'abl', 'value', 'z_t', 'L2_bestFeasible', 'ci_lo', 'ci_hi',
                'L2_bestOpen', 'chosen_hu_mean', 'feasible_hu_frac']
        w.writerow(keys)
        for r in rows:
            s = r['L2_bestFeasible']
            w.writerow([r.get('ceiling'), r.get('abl'), r.get('value'), r['z_t'],
                        s['mean'], s['ci_lo'], s['ci_hi'], r['L2_bestOpen']['mean'],
                        r.get('chosen_hu_mean'), r.get('feasible_hu_frac')])
    print('\n写出 %s + %s_rows.csv（%.1f s）' % (pj, tag, meta['elapsed_s']))


if __name__ == '__main__':
    main()
