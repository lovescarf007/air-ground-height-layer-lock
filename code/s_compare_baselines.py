#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""R3+R10 稿①「结构裂缝」· 基线对比 harness —— 纯几何级（本机 CPU，纯 numpy，无 GPU）。

归属：D:/migrate_to_4090_round6/03_structcrack/（自包含，envelope 在 ../results/）。
本文件从 round4 的同源 harness 移植，路径已对齐 round6；逻辑与数字不变。

为什么是"竖向条带(bar)"目标？
----------------------------
首版把目标当单点，UAV 从远处用上视锥就能"看到"高位目标，结构盲带出不来(gap≈0)。
真实 envelope 的 C_bar_A 在 z_t=15 塌到 0.22，说明目标应是**竖向条带**：
上段细胞需要 UAV 站到它**上方**(下视锥)，限高一旦裁掉这段高度，上段就成了 L2。
本版把每个目标建模成 0.3→z_t 的若干细胞，单视点只覆盖其视锥内的那段细胞，
从而忠实复现"高位目标→上段 L2→覆盖率单调塌"的机制。

对比对象
--------
  ours   : 死区(A2)+ UGV 救援上限(A3)+ 限高硬边界(A4)。
  naive  : 遮挡感知但**死区盲+限高盲+UGV 上限盲**(= OA-NBV/DRAGON/GLIDE/RRF/Broyles
           实质上会"声称"的覆盖)——SOTA 基线代理，非逐行复现。
输出到 ../results/compare_baselines/：3 个 CSV + summary.json + report.html。

实现如实声明（2026-10-19 订正，论文 §5.1 措辞据此改写）
----------------------------------------------------
1. **A4 是内联重实现，不是调用真相源**：本文件 `from feasibility_gate import
   GateParams, judge`，但 `judge(` 的调用点为 0 —— 限高判据内联在 `see_uav()`
   (`if ceiling and ceiling > 0 and h2 > ceiling: return False`) 与
   `candidates()` 的高度层过滤里。语义与 `feasibility_gate.judge` 一致，
   但**不得**声称"reuses the real feasibility_gate"。
2. **UGV 分支接线（同日修复）**：`precompute_vis` 原用 `c[2] >= 0.5` 猜平台类型，
   UGV 候选 UGV_H=0.6 被误判为 UAV ⇒ `see_ugv` 调用数为 0 ⇒ A3 与 UGV pitch
   从未参与。现改为按 UGV_H 精确比对（`is_uav_cand`），并在 `precompute_vis`
   内设运行时自检：任一支调用数为 0 即 raise。
   修复前证据归档在 `results/_archive/compare_baselines_pre_ugvfix_20261019/`。
"""
from __future__ import annotations

def _D(*parts):
    """Release-tree data root (the development tree uses a different folder name)."""
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for _c in (os.path.join(_root, "results", *parts),
               os.path.join(_root, "results", "provenance", *parts),
               os.path.join(_root, *parts)):
        if os.path.exists(_c):
            return _c
    return os.path.join(_root, "results", *parts)



import json, os, csv, math, random
import numpy as np
from feasibility_gate import GateParams, judge  # 限高硬边界 truth source

# --------------------------------------------------------------------------- #
R_SCENE   = 12.0
ZT_MAX    = 7.44      # A3
BETA_LO, BETA_HI = 0.50, 0.75
DEAD_MARGIN = 2.0     # B7 死区半宽
UAV_H_MIN  = 1.0
UGV_H      = 0.6      # UGV 视点离地高度(唯一 UGV 高度层) —— 与 UAV_H_MIN 严格分离
FOV_HALF   = 30.0     # UAV 半视场
PITCH_MAX  = 37.0     # B6 UGV 仰角上限
D_MAX      = 9.1      # 巡检站位半径(场景尺寸封顶, 文档值)
N_TARGETS  = 24
N_SCENES   = 24
SEED       = 20260919
CEILINGS   = [0.0, 4.0, 6.0, 8.0, 12.0, 20.0]
UAV_HS     = [3.0, 4.5, 6.0, 7.5, 9.0, 12.0, 15.0, 20.0, 25.0, 30.0]

OUT = _D("compare_baselines")
os.makedirs(OUT, exist_ok=True)


# --------------------------------------------------------------------------- #
def seg_aabb(p0, p1, c, s):
    c = np.asarray(c, float); s = np.asarray(s, float)
    lo = c - s / 2.0; hi = c + s / 2.0
    d = np.asarray(p1, float) - np.asarray(p0, float)
    t0, t1 = 0.0, 1.0
    for i in range(3):
        if abs(d[i]) < 1e-9:
            if p0[i] < lo[i] or p0[i] > hi[i]:
                return False
        else:
            ta = (lo[i] - p0[i]) / d[i]; tb = (hi[i] - p0[i]) / d[i]
            if ta > tb: ta, tb = tb, ta
            t0 = max(t0, ta); t1 = min(t1, tb)
            if t0 > t1: return False
    return t0 <= t1 and t1 > 0.0 and t0 < 1.0


def los_clear(v, t, boxes):
    if not boxes: return True
    for b in boxes:
        if seg_aabb(v, t, np.asarray(b["center"], float), np.asarray(b["size"], float)):
            return False
    return True


def see_uav(uav, cell, boxes, ceiling, naive=False):
    h2 = float(uav[2]); cz = float(cell[2])
    horiz = math.hypot(uav[0] - cell[0], uav[1] - cell[1])
    if horiz > D_MAX: return False
    if not los_clear(uav, cell, boxes): return False
    if naive:
        return True  # 基线代理：有视线+在站位半径内即声称覆盖
    if h2 < UAV_H_MIN: return False
    if ceiling and ceiling > 0 and h2 > ceiling: return False   # A4 限高硬边界
    dh = h2 - cz
    if abs(dh) < DEAD_MARGIN: return False                       # A2 死区
    ang = math.degrees(math.atan2(abs(dh), horiz + 1e-9))
    return ang <= FOV_HALF


def see_ugv(ugv, cell, boxes, naive=False):
    cz = float(cell[2])
    horiz = math.hypot(ugv[0] - cell[0], ugv[1] - cell[1])
    if horiz > D_MAX: return False
    if not los_clear(ugv, cell, boxes): return False
    if naive: return True
    if cz > ZT_MAX: return False                                 # A3 UGV 够不到
    elev = math.degrees(math.atan2(cz - ugv[2], horiz + 1e-9))
    return elev <= PITCH_MAX


# --------------------------------------------------------------------------- #
def make_scene(rng):
    targets = []   # (xt, yt, zt, n_cells)
    cells = []     # (xt, yt, zc)
    for _ in range(N_TARGETS):
        if rng.random() < 0.45:
            zt = rng.choice([0.3, 2.0, 5.0, 10.0, 15.0])
        else:
            zt = rng.uniform(0.3, 18.0)
        xt = rng.uniform(-R_SCENE, R_SCENE); yt = rng.uniform(-R_SCENE, R_SCENE)
        nc = max(3, int(zt / 1.5) + 1)
        zcs = np.linspace(0.3, zt, nc)
        targets.append((xt, yt, zt, nc))
        for zc in zcs:
            cells.append((xt, yt, float(zc)))
    boxes = []
    for _ in range(2):
        boxes.append({"center": [rng.uniform(-R_SCENE, R_SCENE),
                                  rng.uniform(-R_SCENE, R_SCENE),
                                  rng.uniform(1.5, 6.0)],
                      "size": [rng.uniform(2.0, 4.0)] * 3, "kind": "canopy"})
    return targets, cells, boxes


def is_uav_cand(c):
    """候选平台类型判据。

    历史缺陷(2026-10-19 修复)：原实现用 `c[2] >= 0.5` 猜类型，而 UGV 候选高度
    UGV_H=0.6 >= 0.5 ⇒ 25 个 UGV 候选全部被误判为 UAV，走 see_uav；
    ours 侧因 0.6 < UAV_H_MIN 覆盖 0 cell，naive 侧因 `if naive: return True`
    在高度检查之前而被当成自由地面站 ⇒ see_ugv 调用数为 0，A3(UGV 救援上限
    7.44 m) 与 UGV pitch 37 deg 从未执行。
    修复：UGV 只有唯一高度层 UGV_H，UAV 高度层均 >= UAV_H_MIN > UGV_H，
    故按 UGV_H 精确比对即可无歧义区分。
    """
    return abs(float(c[2]) - UGV_H) > 1e-9


def candidates(ceiling):
    xs = np.linspace(-R_SCENE, R_SCENE, 5); ys = np.linspace(-R_SCENE, R_SCENE, 5)
    if ceiling and ceiling > 0:
        hs = [h for h in UAV_HS if UAV_H_MIN <= h <= ceiling] or [UAV_H_MIN]
    else:
        hs = UAV_HS
    uav = [np.array([x, y, h], float) for x in xs for y in ys for h in hs]
    ugv = [np.array([x, y, UGV_H], float) for x in xs for y in ys]
    return uav + ugv


# 谓词调用计数(自检用)：确认两条平台分支都真正执行
CALL = {"see_uav": 0, "see_ugv": 0}


def precompute_vis(cands, cells, boxes, ceiling, naive):
    out = []
    for c in cands:
        v = np.zeros(len(cells), bool)
        is_uav = is_uav_cand(c)
        for i, cell in enumerate(cells):
            if is_uav:
                CALL["see_uav"] += 1
                v[i] = see_uav(c, cell, boxes, ceiling, naive)
            else:
                CALL["see_ugv"] += 1
                v[i] = see_ugv(c, cell, boxes, naive)
        out.append(v)
    if CALL["see_uav"] == 0 or CALL["see_ugv"] == 0:
        raise RuntimeError(
            "UGV/UAV 分支未同时接线: see_uav=%d, see_ugv=%d —— 拒绝产出证据"
            % (CALL["see_uav"], CALL["see_ugv"]))
    return out


def greedy(vis_list, n_cells):
    covered = np.zeros(n_cells, bool)
    frac = []
    for _ in range(n_cells):
        bestk = -1; best = -1
        for k, v in enumerate(vis_list):
            g = int(np.sum(v & ~covered))
            if g > best: best = g; bestk = k
        if bestk < 0 or best == 0: break
        covered |= vis_list[bestk]
        frac.append(float(np.sum(covered)) / n_cells)
    if not frac: frac = [0.0]
    return frac, covered


# --------------------------------------------------------------------------- #
def run():
    rng = random.Random(SEED)
    ceil_a = 8.0
    step_ours, step_naive = [], []
    blind_ours, blind_naive, zt_all = [], [], []

    for s in range(N_SCENES):
        targets, cells, boxes = make_scene(rng)
        cands = candidates(ceil_a)
        vis_o = precompute_vis(cands, cells, boxes, ceil_a, naive=False)
        vis_n = precompute_vis(cands, cells, boxes, ceil_a, naive=True)
        fo, cov_o = greedy(vis_o, len(cells))
        fn, cov_n = greedy(vis_n, len(cells))
        L = max(len(fo), len(fn))
        fo += [fo[-1]] * (L - len(fo)); fn += [fn[-1]] * (L - len(fn))
        step_ours.append(fo); step_naive.append(fn)
        # 每目标未覆盖细胞占比
        idx = 0; bo = []; bn = []; zz = []
        for (xt, yt, zt, nc) in targets:
            seg_o = ~cov_o[idx:idx + nc]; seg_n = ~cov_n[idx:idx + nc]
            bo.append(float(seg_o.mean())); bn.append(float(seg_n.mean())); zz.append(zt)
            idx += nc
        blind_ours.append(bo); blind_naive.append(bn); zt_all.append(np.array(zz))

    L = max(len(x) for x in step_ours)
    step_ours = [x + [x[-1]] * (L - len(x)) for x in step_ours]
    step_naive = [x + [x[-1]] * (L - len(x)) for x in step_naive]
    a_step = list(range(1, L + 1))
    a_ours = np.array(step_ours).mean(0); a_ours_s = np.array(step_ours).std(0)
    a_naive = np.array(step_naive).mean(0); a_naive_s = np.array(step_naive).std(0)

    edges = [0, 2, 5, 10, 15, 18.01]; labels = ["0-2", "2-5", "5-10", "10-15", "15-18"]
    b_ours, b_naive = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = np.concatenate([(z >= lo) & (z < hi) for z in zt_all])
        if not m.any():
            b_ours.append(0.0); b_naive.append(0.0); continue
        o = np.concatenate([x for x in blind_ours])[m]; n = np.concatenate([x for x in blind_naive])[m]
        b_ours.append(float(o.mean())); b_naive.append(float(n.mean()))

    c_ceil, c_ours_d, c_ours_ds, c_naive_d = [], [], [], []
    for C in CEILINGS:
        cands = candidates(C)
        d_o, d_n = [], []
        for s in range(N_SCENES):
            targets, cells, boxes = make_scene(rng)
            vis_o = precompute_vis(cands, cells, boxes, C, naive=False)
            vis_n = precompute_vis(cands, cells, boxes, C, naive=True)
            _, cov_o = greedy(vis_o, len(cells)); _, cov_n = greedy(vis_n, len(cells))
            d_o.append(float(cov_o.mean())); d_n.append(float(cov_n.mean()))
        c_ceil.append(C); c_ours_d.append(1.0 - float(np.mean(d_o)))
        c_ours_ds.append(float(np.std(d_o))); c_naive_d.append(1.0 - float(np.mean(d_n)))

    # ---- 落盘 ----
    def wcsv(name, rows):
        with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(rows)
    wcsv("coverage_vs_step.csv",
         [["step", "ours_mean", "ours_std", "naive_mean", "naive_std"]] +
         [[a_step[i], f"{a_ours[i]:.4f}", f"{a_ours_s[i]:.4f}",
           f"{a_naive[i]:.4f}", f"{a_naive_s[i]:.4f}"] for i in range(L)])
    wcsv("l2_vs_zt.csv",
         [["zt_bin", "ours_blind_frac", "naive_blind_frac"]] +
         [[labels[i], f"{b_ours[i]:.4f}", f"{b_naive[i]:.4f}"] for i in range(len(labels))])
    wcsv("delta_vs_ceiling.csv",
         [["ceiling", "ours_delta_mean", "ours_delta_std", "naive_delta"]] +
         [[c_ceil[i], f"{c_ours_d[i]:.4f}", f"{c_ours_ds[i]:.4f}", f"{c_naive_d[i]:.4f}"]
          for i in range(len(c_ceil))])
    summary = dict(
        n_scenes=N_SCENES, n_targets=N_TARGETS, seed=SEED, ceiling_default=ceil_a,
        zt_max=ZT_MAX, beta_interval=[BETA_LO, BETA_HI], d_max=D_MAX,
        curve_a=dict(step=a_step, ours=list(np.round(a_ours, 4)),
                     ours_std=list(np.round(a_ours_s, 4)), naive=list(np.round(a_naive, 4))),
        curve_b=dict(bins=labels, ours=b_ours, naive=b_naive),
        curve_c=dict(ceiling=c_ceil, ours_delta=c_ours_d, ours_std=c_ours_ds, naive=c_naive_d),
        sanity_envelope_CbarA_L1_ceil0_medium={
            "zt": [0.3, 2.0, 5.0, 10.0, 15.0],
            "C_bar_A": [0.9735, 0.9164, 0.6697, 0.3872, 0.2186]},
        provenance=dict(
            ugv_wiring="fixed-2026-10-19",
            ugv_wiring_note=("precompute_vis 原用 c[2]>=0.5 判类型，UGV 候选 UGV_H=0.6 "
                             "被误判为 UAV，see_ugv 调用数为 0，A3 与 UGV pitch 未执行；"
                             "现按 UGV_H 精确比对并设运行时自检。修复前归档见 "
                             "results/_archive/compare_baselines_pre_ugvfix_20261019/"),
            feasibility_gate="imported-but-never-invoked (A4 re-implemented inline)",
            predicate_calls=dict(CALL),
            ugv_cand_h=UGV_H, uav_h_min=UAV_H_MIN,
        ),
    )
    with open(os.path.join(OUT, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)

    print("=== R3+R10 稿① 基线对比（ours vs naive 基线代理，bar 目标，round6 自包含）===")
    print("曲线(a) 收敛覆盖率(限高=8m): ours=%.3f  naive=%.3f  gap=%.3f"
          % (a_ours[-1], a_naive[-1], a_naive[-1] - a_ours[-1]))
    print("曲线(b) L2 盲带占比 vs zt: " +
          ", ".join("%s:%.2f" % (labels[i], b_ours[i]) for i in range(len(labels))))
    print("曲线(c) Δ vs 限高: " +
          ", ".join("C=%g→Δ%.2f" % (c_ceil[i], c_ours_d[i]) for i in range(len(c_ceil))))
    print("naive Δ 恒为 0（代理假设死区/限高/救援上限不存在）。")
    print("谓词调用自检: see_uav=%d  see_ugv=%d  (两者均须 >0，否则 raise)"
          % (CALL["see_uav"], CALL["see_ugv"]))
    print("输出:", os.path.abspath(OUT))
    return summary


if __name__ == "__main__":
    run()
