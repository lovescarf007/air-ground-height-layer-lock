# -*- coding: utf-8 -*-
"""方向 C 风险闸门 + D3 L2 成因分型：单一几何真相源（纯几何，CPU 即可）。

本文件是 41/42/43 三个目录共用的**唯一**可见性几何实现。任何脚本需要
「逐(目标,帧) 算 UGV/UAV 可见性 -> L0/L1/L2」都必须从这里导入，禁止再
fork 一份几何循环 —— 历史教训是 42 的 l2_typology_ablation.py 与 43 的
risk_gate.py 各自照抄循环，导致口径可能悄悄漂移。

两个入口
--------
    run_height(...)           -> (counts, drone_only, ugv_only, n_tgt)
                                 兼容旧调用（42 的 phase/mpc/blind_band 脚本在用）
    run_height_typology(...)  -> (counts, drone_only, ugv_only, typ, fail, n_tgt)
                                 超集：额外给出 L2 成因分型与单平台失败归因

为什么先做这个（Round3 手册第 4 步）
----------------------------------
方向 C 的卖点 = 给遮挡谱加第三根轴「目标高度层」，预言
「UAV 对高空目标的 L1 互补率显著高于地面目标」。用最便宜的方式
（几何遮挡分析，无渲染无训练）验证卖点硬度：对一组目标高度 h，
逐(目标,帧) 算可见性 -> occ_level -> L0/L1/L2，看 L1 互补率、尤其是
drone_only（UAV 见、UGV 被挡）占比随高度怎么变。

L2 分型（D3 立论地基）
---------------------
现有协议（C6/P1）只定义了一种 L2 成因：**有遮挡体挡住两机**。D3 发现
还有**另一种成因**：场景里一个遮挡体都没有，目标只是飞出了「UGV 平视锥」
与「UAV 下视锥」之间的几何缝隙。两者 cure 完全不同：

    遮挡型 L2 (occ) : 换站位/绕行可解（A2/C6 现有口径）
    覆盖型 L2 (cov) : 绕行无用，**唯一解是抬高 UAV**（D3 新主张）
    混合型 L2 (mix) : 一台遮挡、一台出锥

对每台平台，不可见(v=0)的原因按优先级判定：
    1) occ : 可见性采样比例 < VIS_THR（有遮挡体挡住）
    2) fov : 目标投影落在视锥/像幅之外（压根没进画面）
两者同时成立时优先记 occ（"有东西挡着"是更本质的失败）。

`run_height_typology(..., no_occ=True)` 做**无遮挡体对照**：把 occ_counts
全部置 0、boxes 清空，其余（场景/运动/相机/目标高度）完全不变。若此时
L2 仍显著 > 0，则覆盖型 L2 独立于遮挡存在 —— 这是整篇立论最硬的一击。

依赖（全部 CPU / numpy）
----------------------
  * 真 occlusion.py（与 ROS 采集侧同口径，slab 带 shrink=0.90）
  * gen_data.py 的几何函数（场景/运动/机器人跟随/相机/可见性/occ_level）
    —— 不调用其 main、不渲染图像，只借几何，所以极快。

目标高度注入：pos[...,2] = h（直接覆盖 z 列），不动 gen_data.py 源码，
避免与 round3 的 patch_target_height.py（4090 铺量用）冲突。

因果对照：每个随机种子内，各高度复用「同一套随机场景」，只变目标 z，
所以 L1 差异纯由高度造成，不被场景随机性污染；多个种子取平均抑制方差。

判定（闸门）
---------
  drone_only L1 占比随高度单调且显著上升（0.3m -> 5m 明显增大）=> 通过，方向 C 成立。
  若基本持平/反转 => 卖点不够硬，需换角度（覆盖盲带 / 感知锥编排）。

迁移：随 round3 包带走；4090 上改 --gen-data-dir / --occ-nodes-dir 指到对应路径，
加大 --scenes/--frames/--density 即可复跑。
43_D3_4090_migration/risk_gate.py 是本文件的**逐字节副本**（同一真相源），
改完这里请同步覆盖，勿单独编辑 43 那份。
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np


# --------------------------------------------------------------------------- #
# 路径（优先用环境变量覆盖，无需改代码）
#   ROUND3_GEN_DIR -> 含 gen_data.py 的目录
#   ROUND3_OCC_DIR -> 含 occlusion.py 的目录
# 这两个引擎模块不随发布包分发，默认值与 risk_gate.py 同目录：若把 gen_data.py
# 与 occlusion.py 放在本文件旁边，无需任何设置即可运行；否则指向它们所在处。
# --------------------------------------------------------------------------- #
_HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_GEN = os.environ.get("ROUND3_GEN_DIR", _HERE)
DEFAULT_OCC = os.environ.get("ROUND3_OCC_DIR", _HERE)


class _Tee(object):
    """同时写 stdout 与 UTF-8 日志文件（避开 PowerShell 管道对中文的解码错乱）。"""

    def __init__(self, path):
        self.f = open(path, 'w', encoding='utf-8')
        self.stdout = sys.stdout

    def write(self, s):
        try:
            self.stdout.write(s)
        except Exception:
            pass
        try:
            self.f.write(s)
        except Exception:
            pass

    def flush(self):
        try:
            self.stdout.flush()
        except Exception:
            pass
        try:
            self.f.flush()
        except Exception:
            pass


def _setup_log(path):
    if not path:
        return
    d = os.path.dirname(os.path.abspath(path))
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)
    sys.stdout = _Tee(path)
    sys.stderr = sys.stdout


def _load_modules(gen_dir: str, occ_dir: str):
    """导入真 occlusion + gen_data，并强制 gen_data 用真模块（口径一致）。"""
    sys.path.insert(0, occ_dir)
    import occlusion as occ
    sys.path.insert(0, gen_dir)
    import gen_data as gd
    gd.occ = occ                      # 强制覆盖 gen_data 内部的 occ 引用
    return occ, gd


def _classify_l2(occ_f: bool, occ_d: bool) -> str:
    """L2 成因分型（唯一口径，供全项目调用）。

    occ_f/occ_d: UGV / UAV 侧"是否被遮挡体挡住"（可见性采样 < VIS_THR）。
    两台都遮挡 -> occ（遮挡型，现有协议已覆盖）
    两台都出锥 -> cov（覆盖型，D3 新发现，现协议会漏判）
    一遮一出   -> mix（混合型）
    """
    if occ_f and occ_d:
        return 'occ'
    if (not occ_f) and (not occ_d):
        return 'cov'
    return 'mix'


# --------------------------------------------------------------------------- #
# 核心几何循环（唯一实现）
# --------------------------------------------------------------------------- #
def run_height_typology(occ, gd, h, rng, n_scenes, frames, dt, max_objs, motive,
                        uav_h, uav_pitch, uav_side, follow_lag, occ_types, density,
                        W, H, jitter, no_occ=False):
    """扫描一个目标高度 h，返回可见性计数 + L2 分型 + 单平台失败归因。

    h 既可作「风险闸门」的目标高度扫描变量，也可作相图的 z 轴格点
    （l2_typology_ablation 用同一个函数扫 (z, h_u) 网格）。

    no_occ=True 时把各类遮挡体数量强制置 0 且清空 boxes（场景/运动/相机
    全部照旧），从而得到"只变遮挡体、其它完全不变"的干净因果对照。

    返回 (counts, drone_only, ugv_only, typ, fail, n_tgt)：
      counts      {0: L0, 1: L1, 2: L2}
      typ         {'occ','cov','mix'}   —— L2 三型（仅 L2 样本计数）
      fail        {'ugv_occ','ugv_fov','uav_occ','uav_fov'} —— 单平台不可见归因
    """
    counts = {0: 0, 1: 0, 2: 0}
    typ = {'occ': 0, 'cov': 0, 'mix': 0}
    fail = {'ugv_occ': 0, 'ugv_fov': 0, 'uav_occ': 0, 'uav_fov': 0}
    drone_only = ugv_only = 0
    n_tgt = 0
    for s in range(n_scenes):
        occ_counts = gd._occ_counts_for(rng, occ_types, density, 18.0)
        if no_occ:
            occ_counts = {t: 0 for t in occ_counts}
        bounds, boxes, _kinds = gd.gen_scene(rng, occ_counts)
        if no_occ:
            boxes = []                             # 双保险：确保场景内无任何遮挡体
        n_obj = int(rng.integers(1, max_objs + 1))
        pos, _ = gd.make_motion(rng, bounds, n_obj, frames, dt, motive)
        # —— 注入目标高度（不动 gen_data 源码）——
        # make_motion 只积分 xy，z 全程不变；这里把 z 列整体抬到 h ± jitter。
        zoff = rng.uniform(-jitter, jitter, size=n_obj)        # 每目标固定偏移
        pos[..., 2] = h + zoff[None, :]
        ugv, uav, ugv_yaw, uav_yaw = gd.make_robot_traj(
            rng, bounds, frames, dt, uav_h, pos, uav_pitch=uav_pitch,
            side_deg=uav_side, follow=True, lag=follow_lag)
        for k in range(frames):
            cam_f = gd.make_cam(ugv[k], ugv_yaw[k], 7.0, W, H)
            cam_d = gd.make_cam(uav[k], float(uav_yaw[k]), uav_pitch, W, H)
            for j in range(n_obj):
                # 视锥 in_fov 判定（与 gen_data.render_view 同口径，逐目标投影）
                qf, _ = gd.project(cam_f, pos[k][j])
                qd, _ = gd.project(cam_d, pos[k][j])
                inf_f = (qf is not None) and (-8 <= qf[0] < cam_f['W'] + 8) and (-8 <= qf[1] < cam_f['H'] + 8)
                inf_d = (qd is not None) and (-8 <= qd[0] < cam_d['W'] + 8) and (-8 <= qd[1] < cam_d['H'] + 8)
                vf_raw = gd._visibility(cam_f['pos'], pos[k][j], boxes)
                vd_raw = gd._visibility(cam_d['pos'], pos[k][j], boxes)
                occ_f = vf_raw < gd.VIS_THR       # UGV 侧：被遮挡？
                occ_d = vd_raw < gd.VIS_THR       # UAV 侧：被遮挡？
                vf = 1 if (not occ_f and inf_f) else 0
                vd = 1 if (not occ_d and inf_d) else 0
                L = gd._occ_level(vd, vf)
                counts[L] += 1
                n_tgt += 1
                if L == 1:
                    if vd and not vf:
                        drone_only += 1
                    elif vf and not vd:
                        ugv_only += 1
                # —— 单平台归因（仅在不可见时计数）——
                if vf == 0:
                    fail['ugv_occ' if occ_f else 'ugv_fov'] += 1
                if vd == 0:
                    fail['uav_occ' if occ_d else 'uav_fov'] += 1
                # —— L2 分型 ——
                if L == 2:
                    typ[_classify_l2(occ_f, occ_d)] += 1
    return counts, drone_only, ugv_only, typ, fail, n_tgt


def run_height(occ, gd, h, rng, n_scenes, frames, dt, max_objs, motive,
               uav_h, uav_pitch, uav_side, follow_lag, occ_types, density,
               W, H, jitter, no_occ=False):
    """兼容旧调用的薄包装：只回 (counts, drone_only, ugv_only, n_tgt)。

    42 的 phase_diagram_fine / mpc_trajectory_demo / blind_band_phase 与
    43 的 moduleB_mpc_rl 都用这个 4 元组签名；几何一律走 run_height_typology。
    """
    counts, drone_only, ugv_only, _typ, _fail, n_tgt = run_height_typology(
        occ, gd, h, rng, n_scenes, frames, dt, max_objs, motive,
        uav_h, uav_pitch, uav_side, follow_lag, occ_types, density,
        W, H, jitter, no_occ=no_occ)
    return counts, drone_only, ugv_only, n_tgt


# --------------------------------------------------------------------------- #
# 聚合 + 判定
# --------------------------------------------------------------------------- #
def aggregate(results, heights, gate_delta=0.05):
    """results: {h: (counts, drone_only, ugv_only, n_tgt[, typ, fail])}。

    兼容 4 元组（旧）与 6 元组（含分型）两种打包；后者会多算 L2 分型占比。
    返回每个高度的占比字典 + 判定结论。
    """
    rows = {}
    for h in heights:
        r = results[h]
        counts, drone_only, ugv_only, n = r[0], r[1], r[2], r[3]
        typ = r[4] if len(r) > 4 else None
        fail = r[5] if len(r) > 5 else None
        tot = counts[0] + counts[1] + counts[2]
        row = {
            'n_tgt_frames': n,
            'L0': counts[0], 'L1': counts[1], 'L2': counts[2],
            'frac_L0': round(counts[0] / max(1, tot), 4),
            'frac_L1': round(counts[1] / max(1, tot), 4),
            'frac_L2': round(counts[2] / max(1, tot), 4),
            'drone_only': drone_only,
            'ugv_only': ugv_only,
            'frac_drone_only': round(drone_only / max(1, tot), 4),
            'frac_ugv_only': round(ugv_only / max(1, tot), 4),
        }
        if typ is not None:
            l2 = counts[2]
            row.update({
                'typ_occ': typ['occ'], 'typ_cov': typ['cov'], 'typ_mix': typ['mix'],
                'frac_occ_of_L2': round(typ['occ'] / max(1, l2), 4),
                'frac_cov_of_L2': round(typ['cov'] / max(1, l2), 4),
                'frac_mix_of_L2': round(typ['mix'] / max(1, l2), 4),
            })
        if fail is not None:
            row.update({
                'ugv_occ_fail': fail['ugv_occ'], 'ugv_fov_fail': fail['ugv_fov'],
                'uav_occ_fail': fail['uav_occ'], 'uav_fov_fail': fail['uav_fov'],
            })
        rows[h] = row
    # 判定：用最低两档 (0.3) 与最高典型档 (5.0) 比较 drone_only L1
    lo, hi = heights[0], 5.0
    if lo in rows and hi in rows:
        d_lo = rows[lo]['frac_drone_only']
        d_hi = rows[hi]['frac_drone_only']
        delta = round(d_hi - d_lo, 4)
        # 单调性：drone_only 占比沿高度升序不应出现"明显反转"
        seq = [rows[hh]['frac_drone_only'] for hh in heights]
        monotonic = all(seq[i] <= seq[i + 1] + 1e-9 for i in range(len(seq) - 1))
        passed = (delta >= gate_delta) and monotonic
        verdict = {
            'compared': f"{lo}m vs {hi}m",
            'drone_only_lo': d_lo, 'drone_only_hi': d_hi,
            'delta_drone_only': delta,
            'monotonic_non_decreasing': monotonic,
            'gate_delta': gate_delta,
            'PASS': passed,
            'interpretation': (
                "drone_only L1 随目标升高显著上升且无反转 => 目标高度层确能撬动"
                "空地非对称互补，方向 C 卖点成立，可去 4090 铺量。"
                if passed else
                "drone_only L1 随高度变化不显著或反转 => 「L1 互补率」卖点不够硬，"
                "需改论「覆盖盲带 / 感知锥编排」（目标飞出任一平台视锥）而非互补率。"),
        }
    else:
        verdict = {'PASS': None, 'note': '未同时含 0.3m 与 5.0m 档，跳过自动判定。'}
    return rows, verdict


def _print(rows, verdict, heights, show_typology=True):
    print('\n=== 风险闸门：目标高度 -> L0/L1/L2 互补率（纯几何, CPU）===')
    hdr = '%-7s %9s %9s %9s %10s %10s %10s %10s %10s'
    print(hdr % ('高度(m)', 'L0%', 'L1%', 'L2%',
                 'droneOnly%', 'ugvOnly%', 'nL1', 'nDrone', 'nUGV'))
    for h in heights:
        r = rows[h]
        print('%-7.1f %8.1f%% %8.1f%% %8.1f%% %9.1f%% %9.1f%% %9d %9d %9d'
              % (h, r['frac_L0'] * 100, r['frac_L1'] * 100, r['frac_L2'] * 100,
                 r['frac_drone_only'] * 100, r['frac_ugv_only'] * 100,
                 r['L1'], r['drone_only'], r['ugv_only']))
    print('L1% = 恰一机可见占比（协同价值区）；droneOnly% = 其中 UAV 见/UGV 被挡（空侧补地侧缺口）')
    print('ugvOnly% = UGV 见/UAV 被挡（地侧补空侧缺口）。卖点看 droneOnly% 随高度是否升。')

    has_typ = any('typ_cov' in rows[h] for h in heights)
    if show_typology and has_typ:
        print('\n--- L2 成因分型（占该高度全部 L2 的比例）---')
        print(hdr % ('高度(m)', 'occ%', 'cov%', 'mix%', 'nL2', 'nOcc', 'nCov', 'nMix', 'cov份额'))
        for h in heights:
            r = rows[h]
            l2 = r['L2']
            print('%-7.1f %8.1f%% %8.1f%% %8.1f%% %9d %9d %9d %9d %8.1f%%'
                  % (h, r['frac_occ_of_L2'] * 100, r['frac_cov_of_L2'] * 100,
                     r['frac_mix_of_L2'] * 100, l2, r['typ_occ'], r['typ_cov'],
                     r['typ_mix'], r['frac_cov_of_L2'] * 100))
        print('occ=两机都被遮挡(绕行可解,现有协议已覆盖)；cov=两机都出视锥(绕行无用,唯一解抬高 UAV)；')
        print('mix=一台遮挡一台出锥。cov 份额高 => D3「覆盖盲带」主张成立，现协议会整段漏判。')

    if verdict.get('PASS') is not None:
        print('\n=== 判定 ===')
        print('  对比 %s：drone_only L1 = %.1f%% -> %.1f%%（Δ=%.1f 个百分点）'
              % (verdict['compared'], verdict['drone_only_lo'] * 100,
                 verdict['drone_only_hi'] * 100, verdict['delta_drone_only'] * 100))
        print('  单调非减: %s   闸门阈值 Δ≥%.0f%%: %s'
              % (verdict['monotonic_non_decreasing'], verdict['gate_delta'] * 100,
                 '满足' if verdict['delta_drone_only'] >= verdict['gate_delta'] else '未满足'))
        print('  >>> 闸门 %s' % ('✅ 通过' if verdict['PASS'] else '❌ 未通过'))
        print('  解读: ' + verdict['interpretation'])


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--heights', type=float, nargs='+',
                    default=[0.3, 2.0, 5.0, 10.0],
                    help='扫描的目标高度(米)。首档常作地面、含 5.0 作空中主对比。')
    ap.add_argument('--scenes', type=int, default=60)
    ap.add_argument('--frames', type=int, default=40)
    ap.add_argument('--dt', type=float, default=0.25)
    ap.add_argument('--max-objs', type=int, default=3)
    ap.add_argument('--motive', default='mix',
                    choices=['mix', 'linear', 'waypoint', 'cv_noise', 'evasive', 'static'])
    ap.add_argument('--seeds', type=int, default=3, help='随机种子数（平均抑制场景方差）')
    ap.add_argument('--base-seed', type=int, default=20260917)
    ap.add_argument('--density', default='medium', choices=['sparse', 'medium', 'dense'])
    ap.add_argument('--occ-types', default='wall,trunk,canopy',
                    help='遮挡体类型子集：wall/trunk/canopy/furniture/person')
    ap.add_argument('--uav-h', type=float, default=6.5, help='UAV 悬停高度(米)')
    ap.add_argument('--uav-pitch', type=float, default=55.0, help='UAV 俯角(度)')
    ap.add_argument('--uav-side', type=float, default=60.0,
                    help='UAV 站方位角(度)，以 UGV→目标 为基准。0=最互补,180=最相关')
    ap.add_argument('--follow-lag', type=float, default=0.35)
    ap.add_argument('--img', type=int, default=64, help='相机分辨率(仅用于视锥判定,不渲染)')
    ap.add_argument('--jitter', type=float, default=0.3,
                    help='目标高度抖动(米)，每目标固定偏移，模拟真实高度分布')
    ap.add_argument('--no-occ', action='store_true',
                    help='因果对照：去掉全部遮挡体（其余设置完全不变），用于验证覆盖型 L2 独立于遮挡')
    ap.add_argument('--no-typology', action='store_true',
                    help='打印时不展示 L2 分型表（分型仍会计算，仅影响输出）')
    ap.add_argument('--gate-delta', type=float, default=0.05,
                    help='闸门阈值：drone_only L1(5m)-drone_only L1(0.3m) ≥ 此值且单调 => 通过')
    ap.add_argument('--gen-data-dir', default=DEFAULT_GEN)
    ap.add_argument('--occ-nodes-dir', default=DEFAULT_OCC)
    ap.add_argument('--out', default=None, help='结果 JSON 输出路径')
    ap.add_argument('--log', default=None, help='UTF-8 日志文件（同时打印到屏幕）')
    a = ap.parse_args()

    _setup_log(a.log)
    occ, gd = _load_modules(a.gen_data_dir, a.occ_nodes_dir)
    occ_types = [t.strip() for t in a.occ_types.split(',') if t.strip() in gd.OCC_TYPES]
    if not occ_types:
        occ_types = ['wall', 'trunk', 'canopy']
    W = H = a.img
    heights = sorted(set(a.heights))

    # 每个高度累计跨种子的计数（counts 可加，末了再算占比）
    def _zero():
        return ({0: 0, 1: 0, 2: 0}, 0, 0, 0,
                {'occ': 0, 'cov': 0, 'mix': 0},
                {'ugv_occ': 0, 'ugv_fov': 0, 'uav_occ': 0, 'uav_fov': 0})

    acc = {h: _zero() for h in heights}

    print('风险闸门启动：heights=%s scenes=%d frames=%d seeds=%d density=%s%s'
          % (heights, a.scenes, a.frames, a.seeds, a.density,
             '  【no-occ 无遮挡体对照】' if a.no_occ else ''))
    for si in range(a.seeds):
        seed = a.base_seed + si
        for h in heights:
            # 同种子内各高度用同一 rng => 同一套随机场景，只变目标 z（干净因果对照）
            rng = np.random.default_rng(seed)
            c, d, u, t, f, n = run_height_typology(
                occ, gd, h, rng, a.scenes, a.frames, a.dt, a.max_objs, a.motive,
                a.uav_h, a.uav_pitch, a.uav_side, a.follow_lag, occ_types, a.density,
                W, H, a.jitter, no_occ=a.no_occ)
            prev = acc[h]
            acc[h] = (
                {0: prev[0][0] + c[0], 1: prev[0][1] + c[1], 2: prev[0][2] + c[2]},
                prev[1] + d, prev[2] + u, prev[3] + n,
                {k: prev[4][k] + t[k] for k in t},
                {k: prev[5][k] + f[k] for k in f})
            print('  seed %d  h=%.1fm -> L0/L1/L2=%d/%d/%d  drone_only=%d ugv_only=%d  '
                  'L2分型 occ/cov/mix=%d/%d/%d'
                  % (si, h, c[0], c[1], c[2], d, u, t['occ'], t['cov'], t['mix']))

    packed = {h: acc[h] for h in heights}
    rows, verdict = aggregate(packed, heights, gate_delta=a.gate_delta)
    _print(rows, verdict, heights, show_typology=not a.no_typology)

    if a.out:
        out = {'heights': heights, 'no_occ': a.no_occ,
               'params': vars(a), 'rows': rows, 'verdict': verdict}
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print('\n结果已写 ->', a.out)


if __name__ == '__main__':
    main()
