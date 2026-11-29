#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R3+R10 稿①「结构裂缝」· 真·联合可见性扫描（joint 2x2 + L2 成因分型）。

## 为什么要有这个脚本（口径勘误，2026-09-21）

envelope 里的 `C_A / C_B / C_bar_A / C_bar_B` **不是**「UAV 单平台 / UGV 单平台」，
而是**同一台 UAV 的两种站位约束下、UAV∪UGV 的并集覆盖率**：

    C[scene, h_u]   = (counts[0] + counts[1]) / n_tgt      # 至少一台看见的比例
    C_A  = max over h_u            （不限高，规划器挑最优站位）
    C_B  = max over FEASIBLE h_u   （限高门后的最优可行站位）
    C_bar_A / C_bar_B  = 各自的「对所有 h_u 取均值」版本

而 `_occ_level(vd, vf)` 的定义是：两机都见=L0，恰一机见=L1，两机都不见=L2。
因此 **L2(双盲) = 1 − 并集覆盖率**，是**精确恒等式**，不需要任何独立性假设：

    L2_at_best        = 1 − C_A      （开放/不限高最优站位下的残余双盲）
    L2_at_best_feas   = 1 − C_B      （限高门后最优可行站位下的残余双盲）★主指标
    L2_bar_*          = 1 − C_bar_*  （不挑站位、全高度平均下的双盲）

旧口径 `L2 := (1−C_bar_A)(1−C_bar_B)` 把「同一并集量的两个约束版本」当成
「两个平台」，既不是双盲、也不是任何可解释的量，**已废止**。

## 本脚本新增（envelope 里没有、且本机可算）

把 `run_height_typology` 丢掉的 2×2 联合表捡回来，逐 (scene, h_u) 记录：

    n_both   = L0        n_uav_only = drone_only      n_ugv_only = ugv_only
    n_neither= L2
    C_uav = (L0+drone_only)/n_tgt        C_ugv = (L0+ugv_only)/n_tgt

从而在**选定的站位**上给出：
  * 单平台各自可见率 → 盲带到底是谁看不见；
  * L2 成因分型 occ/cov/mix（两机都被挡 / 两机都出锥 / 一挡一出）
    → **cov 型占主导 = 几何/视锥盲区，不是遮挡**，即「结构裂缝」的因果证据；
  * 单平台失败归因 ugv_occ/ugv_fov/uav_occ/uav_fov。

## 依赖
需要 gen_data / occlusion 两个引擎模块，它们**不随本包分发**（见包内 README 第 2 节）。
用 --gen-dir / --occ-dir 指定其所在目录，或设 ROUND3_GEN_DIR / ROUND3_OCC_DIR。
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

OUT = _D("joint")

UNIFIED = dict(frames=12, dt=0.25, max_objs=3, motive='mix', jitter=0.30,
               uav_pitch=55.0, uav_side=60.0, follow_lag=0.35, W=320, H=200,
               occ_types=['wall', 'trunk', 'canopy'])


def scene_seed(base, ci, zi, si):
    """与 s_multiscene.py 逐字一致（改一行就和 envelope 对不上了）。"""
    return int(base) + si * 7919 + ci * 1009 + zi * 101


def eval_joint(occ, gd, seed, zt, uh, P):
    """一次 run_height_typology，把 2x2 联合表与分型全部取出。"""
    rng = np.random.default_rng(seed)
    counts, do, uo, typ, fail, n_tgt = rg.run_height_typology(
        occ, gd, zt, rng, 1, P['frames'], P['dt'], P['max_objs'], P['motive'],
        uh, P['uav_pitch'], P['uav_side'], P['follow_lag'],
        P['occ_types'], P['density'], P['W'], P['H'], P['jitter'])
    return counts, do, uo, typ, fail, n_tgt


def eval_feasible(gd, seed, zt, uh, P, gp):
    """与 s_multiscene.eval_feasible 逐字一致（走 FG.judge 唯一入口）。"""
    sc = SR.build_scene(gd, seed, zt, uh, P, P['ceiling'])
    boxes = sc['boxes'] if P['ceiling_in_clearance'] else [
        b for b in sc['boxes']
        if not (isinstance(b, dict) and b.get('kind') == 'ceiling')]
    gj = FG.judge(uh, sc['uav'], boxes, gp)
    return bool(gj['feasible']), gj['reason'], gj['min_dist']


def mean_ci(x, boot=4000, seed=12345):
    a = np.asarray(list(x), float)
    if a.size == 0:
        return dict(mean=None, std=None, ci_lo=None, ci_hi=None, n=0)
    r = np.random.default_rng(seed)
    idx = r.integers(0, a.size, size=(boot, a.size))
    bs = a[idx].mean(axis=1)
    return dict(mean=round(float(a.mean()), 6), std=round(float(a.std(ddof=1)), 6),
                ci_lo=round(float(np.percentile(bs, 2.5)), 6),
                ci_hi=round(float(np.percentile(bs, 97.5)), 6), n=int(a.size))


def _fmt(v):
    """0.0 与 None 都要能正常显示（不能用 `v or nan`，0.0 会被吞掉）。"""
    return float('nan') if v is None else float(v)


def main():
    ap = argparse.ArgumentParser(description='真·联合可见性扫描（2x2 + 成因分型）')
    ap.add_argument('--gen-dir', default=rg.DEFAULT_GEN)
    ap.add_argument('--occ-dir', default=rg.DEFAULT_OCC)
    ap.add_argument('--scenes', type=int, default=40)
    ap.add_argument('--heights', type=float, nargs='+', default=[0.3, 2.0, 5.0, 10.0, 15.0])
    ap.add_argument('--uav-hs', type=float, nargs='+',
                    default=[3.0, 4.5, 6.0, 7.5, 9.0, 12.0, 15.0, 20.0, 25.0, 30.0])
    ap.add_argument('--ceilings', type=float, nargs='+', default=[0.0, 4.0, 6.0, 8.0, 12.0, 20.0])
    ap.add_argument('--densities', nargs='+', default=['sparse', 'medium', 'dense'])
    ap.add_argument('--clearance', type=float, default=0.6)
    ap.add_argument('--uav-h-min', type=float, default=1.0)
    ap.add_argument('--uav-h-max', type=float, default=40.0)
    ap.add_argument('--seed', type=int, default=20260919)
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
    heights = list(a.heights)

    cfgs = [dict(ceiling=float(c), density=d) for c in a.ceilings for d in a.densities]
    P = dict(frames=UNIFIED['frames'], dt=UNIFIED['dt'], max_objs=UNIFIED['max_objs'],
             motive=UNIFIED['motive'], jitter=UNIFIED['jitter'],
             uav_pitch=UNIFIED['uav_pitch'], uav_side=UNIFIED['uav_side'],
             follow_lag=UNIFIED['follow_lag'], W=UNIFIED['W'], H=UNIFIED['H'],
             occ_types=list(UNIFIED['occ_types']), density='medium',
             ceiling=cfgs[0]['ceiling'], base_seed=a.seed,
             clearance=a.clearance, uav_h_min=a.uav_h_min, uav_h_max=a.uav_h_max,
             ceiling_in_clearance=False, uav_hs=uhs, cfgs=cfgs)

    t0 = time.time()
    print('=== joint 扫描 === scenes=%d heights=%s cfgs=%d uav_hs=%s'
          % (a.scenes, heights, len(cfgs), uhs))

    rows = []          # 逐 (cfg,z) 一条汇总
    for ci, cfg in enumerate(cfgs):
        P['ceiling'] = cfg['ceiling']
        P['density'] = cfg['density']
        gp = FG.GateParams(ceiling=float(cfg['ceiling']), clearance=a.clearance,
                           uav_h_min=a.uav_h_min, uav_h_max=a.uav_h_max, apply=True)
        key = 'ceil%g_%s' % (cfg['ceiling'], cfg['density'])
        for zi, zt in enumerate(heights):
            S, U = a.scenes, len(uhs)
            N = dict(both=np.zeros((S, U)), neither=np.zeros((S, U)),
                     uav_only=np.zeros((S, U)), ugv_only=np.zeros((S, U)),
                     n_tgt=np.zeros((S, U)))
            TYP = {k: np.zeros((S, U)) for k in ('occ', 'cov', 'mix')}
            FAIL = {k: np.zeros((S, U)) for k in
                    ('ugv_occ', 'ugv_fov', 'uav_occ', 'uav_fov')}
            F = np.zeros((S, U), bool)
            for si in range(S):
                seed = scene_seed(a.seed, ci, zi, si)
                for ui, uh in enumerate(uhs):
                    c, do, uo, typ, fail, n_tgt = eval_joint(occ, gd, seed, zt, uh, P)
                    N['both'][si, ui] = c[0]
                    N['neither'][si, ui] = c[2]
                    N['uav_only'][si, ui] = do
                    N['ugv_only'][si, ui] = uo
                    N['n_tgt'][si, ui] = n_tgt
                    for k in TYP:
                        TYP[k][si, ui] = typ[k]
                    for k in FAIL:
                        FAIL[k][si, ui] = fail[k]
                    F[si, ui], _why, _d = eval_feasible(gd, seed, zt, uh, P, gp)

            n = np.maximum(N['n_tgt'], 1.0)
            union = (N['both'] + N['uav_only'] + N['ugv_only']) / n     # = 1 - L2
            # —— 站位选择：规划器在可行集内挑 union 最大的 h_u ——
            has_f = F.any(axis=1)
            masked = np.where(F, union, -np.inf)
            ui_best = np.where(has_f, np.argmax(masked, axis=1), -1)
            ui_best_all = np.argmax(union, axis=1)                       # 不限高

            def pick(arr):
                """按 ui_best（可行最优）逐场景取值；无可行站位 → NaN。"""
                out = np.full(S, np.nan)
                for i in range(S):
                    if ui_best[i] >= 0:
                        out[i] = arr[i, int(ui_best[i])]
                return out

            def pick_all(arr):
                return np.array([arr[i, int(ui_best_all[i])] for i in range(S)])

            L2_best_feas = pick(1.0 - union)          # ★主指标
            L2_best_all = pick_all(1.0 - union)
            C_uav_feas = pick((N['both'] + N['uav_only']) / n)
            C_ugv_feas = pick((N['both'] + N['ugv_only']) / n)
            both_feas = pick(N['both'] / n)
            # 池化口径（按 n_tgt 加权，避免小样本场景被放大）
            # ⚠ 无可行站位的场景 pick() 返回 NaN，必须用 nansum，否则整格分型被污染成 nan
            pn = np.nansum(pick(N['n_tgt']))
            n_neither = np.nansum(pick(N['neither']))
            L2_pool_feas = float(n_neither / max(pn, 1e-9))
            typ_frac = {k: float(np.nansum(pick(TYP[k])) / max(n_neither, 1e-9))
                        for k in TYP}

            rows.append(dict(
                cfg=key, ceiling=float(cfg['ceiling']), density=cfg['density'],
                z_t=float(zt), scenes=S, n_uav_hs=U,
                L2_at_best_feasible=mean_ci(L2_best_feas[has_f]),
                L2_at_best_unconstrained=mean_ci(L2_best_all),
                L2_bar=mean_ci((1.0 - union).mean(axis=1)),
                union_at_best_feasible=mean_ci(pick(union)[has_f]),
                union_at_best_unconstrained=mean_ci(pick_all(union)),
                union_bar=mean_ci(union.mean(axis=1)),
                C_uav_at_best_feasible=mean_ci(C_uav_feas[has_f]),
                C_ugv_at_best_feasible=mean_ci(C_ugv_feas[has_f]),
                both_frac_at_best_feasible=mean_ci(both_feas[has_f]),
                L2_pooled_at_best_feasible=round(L2_pool_feas, 6),
                L2_typology_frac={k: round(v, 4) for k, v in typ_frac.items()},
                fail_at_best_feasible={k: round(float(np.nansum(pick(FAIL[k])) / max(pn, 1e-9)), 4)
                                       for k in FAIL},
                n_scenes_no_feasible=int((~has_f).sum()),
                feasible_hu_frac=round(float(F.mean()), 4),
                frac_empty_feasible=round(float(1.0 - has_f.mean()), 4)))
            print('  %-14s z=%-5.1f  L2@bestFeas=%.4f  L2@bestOpen=%.4f  '
                  'C_uav=%.3f C_ugv=%.3f  cov%%=%.2f  feas=%.3f'
                  % (key, zt, _fmt(rows[-1]['L2_at_best_feasible']['mean']),
                     _fmt(rows[-1]['L2_at_best_unconstrained']['mean']),
                     _fmt(rows[-1]['C_uav_at_best_feasible']['mean']),
                     _fmt(rows[-1]['C_ugv_at_best_feasible']['mean']),
                     typ_frac['cov'], rows[-1]['feasible_hu_frac']))

    meta = dict(kind='structcrack_joint_2x2',
                note='L2(双盲)=1-union，精确恒等式，无独立性假设；'
                     'C_A/C_B 是同一并集量在「最优站位/最优可行站位」下的两个版本',
                seed_rule='base + scene*7919 + cfg*1009 + z_idx*101',
                seed_base=a.seed, scenes=a.scenes, heights=heights, uav_hs=uhs,
                ceilings=a.ceilings, densities=a.densities, clearance=a.clearance,
                uav_h_min=a.uav_h_min, uav_h_max=a.uav_h_max,
                unified={k: UNIFIED[k] for k in
                         ('frames', 'dt', 'max_objs', 'motive', 'jitter',
                          'uav_pitch', 'uav_side', 'follow_lag', 'W', 'H')},
                gen_dir=a.gen_dir, occ_dir=a.occ_dir,
                elapsed_s=round(time.time() - t0, 1))
    payload = dict(meta=meta, rows=rows)
    pj = os.path.join(a.out, 'joint_evidence.json')
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    # —— 长表 CSV ——
    with open(os.path.join(a.out, 'joint_L2_by_cfg.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['cfg', 'ceiling', 'density', 'z_t',
                    'L2_at_best_feasible', 'L2_ci_lo', 'L2_ci_hi',
                    'L2_at_best_unconstrained', 'L2_bar',
                    'C_uav', 'C_ugv', 'both_frac', 'L2_pooled',
                    'typ_occ', 'typ_cov', 'typ_mix', 'feasible_hu_frac'])
        for r in rows:
            l2 = r['L2_at_best_feasible']
            w.writerow([r['cfg'], r['ceiling'], r['density'], r['z_t'],
                        l2['mean'], l2['ci_lo'], l2['ci_hi'],
                        r['L2_at_best_unconstrained']['mean'], r['L2_bar']['mean'],
                        r['C_uav_at_best_feasible']['mean'], r['C_ugv_at_best_feasible']['mean'],
                        r['both_frac_at_best_feasible']['mean'], r['L2_pooled_at_best_feasible'],
                        r['L2_typology_frac']['occ'], r['L2_typology_frac']['cov'],
                        r['L2_typology_frac']['mix'], r['feasible_hu_frac']])

    print('\n写出 %s + joint_L2_by_cfg.csv（%.1f s）' % (pj, meta['elapsed_s']))
    return payload


if __name__ == '__main__':
    main()
